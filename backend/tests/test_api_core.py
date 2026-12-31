from typing import Annotated

from fastapi import Depends
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.core.auth_boundary import AuthContext, require_authenticated_user, require_roles
from app.core.config import Settings
from app.core.exceptions import AppError, ConflictError, NotFoundError
from app.core.logging import sanitize_log_payload
from app.core.pagination import PaginationParams, apply_sorting
from app.main import create_app
from app.models.academic import Institution


def test_request_id_echoed_when_valid_and_replaced_when_invalid() -> None:
    client = TestClient(create_app())

    valid_res = client.get("/api/v1/health", headers={"X-Request-ID": "req-valid_12345"})
    assert valid_res.status_code == 200
    assert valid_res.headers["X-Request-ID"] == "req-valid_12345"

    invalid_res = client.get("/api/v1/health", headers={"X-Request-ID": "bad id!;\n"})
    assert invalid_res.status_code == 200
    generated = invalid_res.headers["X-Request-ID"]
    assert generated != "bad id!;\n"
    assert len(generated) == 32


def test_security_headers_present_on_success_and_error_responses() -> None:
    app = create_app()

    @app.get("/api/v1/_test-error")
    def raise_error() -> None:
        raise NotFoundError("Item not found")

    client = TestClient(app)

    for path, expected_status in [("/api/v1/health", 200), ("/api/v1/_test-error", 404)]:
        res = client.get(path)
        assert res.status_code == expected_status
        assert res.headers["X-Content-Type-Options"] == "nosniff"
        assert res.headers["X-Frame-Options"] == "DENY"
        assert res.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
        assert res.headers["Cache-Control"] == "no-store"


def test_structured_error_response_and_sanitized_validation() -> None:
    app = create_app()

    class Payload(BaseModel):
        secret_code: str
        count: int

    @app.post("/api/v1/_test-validate")
    def validate_endpoint(body: Payload) -> dict[str, int]:
        return {"count": body.count}

    @app.get("/api/v1/_test-conflict")
    def conflict_endpoint() -> None:
        raise ConflictError("Duplicate code")

    @app.get("/api/v1/_test-boom")
    def boom_endpoint() -> None:
        raise RuntimeError("SELECT * FROM users WHERE password_hash='leak'")

    client = TestClient(app, raise_server_exceptions=False)

    val_res = client.post(
        "/api/v1/_test-validate",
        json={"secret_code": "DO_NOT_ECHO_VALUE", "count": "not_an_int"},
    )
    assert val_res.status_code == 422
    val_body = val_res.json()
    assert val_body["error"]["code"] == "VALIDATION_ERROR"
    assert val_body["error"]["request_id"] == val_res.headers["X-Request-ID"]
    assert "DO_NOT_ECHO_VALUE" not in val_res.text

    conf_res = client.get("/api/v1/_test-conflict")
    assert conf_res.status_code == 409
    assert conf_res.json()["error"]["code"] == "CONFLICT"

    boom_res = client.get("/api/v1/_test-boom")
    assert boom_res.status_code == 500
    assert boom_res.json()["error"]["code"] == "INTERNAL_SERVER_ERROR"
    assert "password_hash" not in boom_res.text
    assert "SELECT" not in boom_res.text


def test_openapi_disabled_in_production_and_enabled_in_dev() -> None:
    dev_client = TestClient(create_app(Settings(app_env="development")))
    assert dev_client.get("/openapi.json").status_code == 200
    assert dev_client.get("/docs").status_code == 200

    prod_client = TestClient(
        create_app(
            Settings(
                app_env="production",
                session_hmac_secret="prod-test-session-hmac-secret-32chars!",
                csrf_hmac_secret="prod-test-csrf-hmac-secret-32chars-min!",
                mfa_encryption_key="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            )
        )
    )
    assert prod_client.get("/openapi.json").status_code == 404
    assert prod_client.get("/docs").status_code == 404
    assert prod_client.get("/redoc").status_code == 404


def test_auth_boundary_fails_closed_even_with_forged_headers() -> None:
    app = create_app()

    @app.get("/api/v1/_test-protected")
    def protected(
        ctx: Annotated[AuthContext, Depends(require_authenticated_user)],
    ) -> dict[str, str]:
        return {"user": str(ctx.user_id)}

    admin_dep = Depends(require_roles("admin"))

    @app.get("/api/v1/_test-admin")
    def admin_only(ctx: Annotated[AuthContext, admin_dep]) -> dict[str, str]:
        return {"user": str(ctx.user_id)}

    client = TestClient(app)
    forged_headers = {
        "X-User-Id": "00000000-0000-0000-0000-000000000001",
        "X-Role": "admin",
        "X-Institution-Id": "00000000-0000-0000-0000-000000000002",
    }

    r1 = client.get("/api/v1/_test-protected", headers=forged_headers)
    assert r1.status_code == 401
    assert r1.json()["error"]["code"] == "AUTHENTICATION_REQUIRED"

    r2 = client.get("/api/v1/_test-admin", headers=forged_headers)
    assert r2.status_code == 401
    assert r2.json()["error"]["code"] == "AUTHENTICATION_REQUIRED"


def test_pagination_limits_and_sorting_allowlist() -> None:
    params = PaginationParams()
    assert params.page == 1
    assert params.page_size == 20
    assert params.offset == 0

    from pydantic import ValidationError

    try:
        PaginationParams(page=0)
        raise AssertionError("Expected ValidationError for page=0")
    except ValidationError:
        pass

    try:
        PaginationParams(page_size=101)
        raise AssertionError("Expected ValidationError for page_size=101")
    except ValidationError:
        pass

    from sqlalchemy import select

    stmt = select(Institution)
    sorted_stmt = apply_sorting(
        stmt,
        sort_by="name",
        sort_dir="asc",
        allowed_fields={"name": Institution.name, "code": Institution.code},
        tie_breaker=Institution.id,
    )
    assert "ORDER BY institutions.name ASC, institutions.id ASC" in str(sorted_stmt)

    try:
        apply_sorting(
            stmt,
            sort_by="password_hash",
            sort_dir="asc",
            allowed_fields={"name": Institution.name},
            tie_breaker=Institution.id,
        )
        raise AssertionError("Expected AppError for disallowed sort field")
    except AppError as exc:
        assert exc.status_code == 400
        assert exc.code == "INVALID_SORT_FIELD"


def test_structured_log_redaction() -> None:
    payload = {
        "method": "POST",
        "path": "/api/v1/auth/login",
        "password": "my-secret-password",
        "nested": {
            "token": "raw-token-123",
            "totp_secret": "JBSWY3DPEHPK3PXP",
            "safe_field": "ok",
        },
        "authorization": "Bearer abc",
    }
    sanitized = sanitize_log_payload(payload)
    assert sanitized["password"] == "[REDACTED]"
    assert sanitized["authorization"] == "[REDACTED]"
    assert sanitized["nested"]["token"] == "[REDACTED]"
    assert sanitized["nested"]["totp_secret"] == "[REDACTED]"
    assert sanitized["nested"]["safe_field"] == "ok"


def test_validation_redacts_custom_value_error_and_extra_field_names() -> None:
    from pydantic import ConfigDict, field_validator

    app = create_app()

    class StrictInput(BaseModel):
        model_config = ConfigDict(extra="forbid")
        code: str

        @field_validator("code")
        @classmethod
        def reject_bad(cls, val: str) -> str:
            raise ValueError(f"Rejected secret input: {val}")

    @app.post("/api/v1/_test-strict")
    def strict_ep(body: StrictInput) -> dict[str, str]:
        return {"code": body.code}

    client = TestClient(app)

    r_val = client.post("/api/v1/_test-strict", json={"code": "SENSITIVE_TOKEN_XYZ"})
    assert r_val.status_code == 422
    assert "SENSITIVE_TOKEN_XYZ" not in r_val.text

    r_extra = client.post(
        "/api/v1/_test-strict",
        json={"code": "ok", "user_secret_field_name": "secret_val"},
    )
    assert r_extra.status_code == 422
    assert "user_secret_field_name" not in r_extra.text
    assert "secret_val" not in r_extra.text


def test_unmatched_route_does_not_log_raw_path_and_cors_preflight_works(caplog) -> None:
    import logging

    app = create_app()
    client = TestClient(app)

    with caplog.at_level(logging.INFO, logger="dsa_virtual_lab.http"):
        res = client.get("/api/v1/nonexistent/secret-activation-token-999")
        assert res.status_code == 404
        assert res.headers["X-Content-Type-Options"] == "nosniff"
        assert "X-Request-ID" in res.headers

    assert "secret-activation-token-999" not in caplog.text
    assert "<unmatched>" in caplog.text

    cors_res = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert cors_res.status_code == 200
    assert cors_res.headers.get("access-control-allow-origin") == "http://localhost:3000"


def test_integrity_error_distinguishes_known_constraints_from_unexpected_db_errors() -> None:
    from sqlalchemy.exc import IntegrityError

    app = create_app()

    class _FakeOrig(Exception):
        def __init__(self, sqlstate: str | None) -> None:
            super().__init__("raw sql detail")
            self.sqlstate = sqlstate

    @app.get("/api/v1/_test-23505")
    def err_23505() -> None:
        raise IntegrityError("INSERT ...", {}, _FakeOrig("23505"))

    @app.get("/api/v1/_test-23503")
    def err_23503() -> None:
        raise IntegrityError("INSERT ...", {}, _FakeOrig("23503"))

    @app.get("/api/v1/_test-unknown-db")
    def err_unknown() -> None:
        raise IntegrityError("SELECT password_hash ...", {}, _FakeOrig("42000"))

    client = TestClient(app)

    r1 = client.get("/api/v1/_test-23505")
    assert r1.status_code == 409
    assert r1.json()["error"]["code"] == "CONFLICT"

    r2 = client.get("/api/v1/_test-23503")
    assert r2.status_code == 400
    assert r2.json()["error"]["code"] == "CONSTRAINT_VIOLATION"

    r3 = client.get("/api/v1/_test-unknown-db")
    assert r3.status_code == 500
    assert r3.json()["error"]["code"] == "INTERNAL_SERVER_ERROR"
    assert "password_hash" not in r3.text
    assert "SELECT" not in r3.text
