from fastapi.testclient import TestClient

from app.api.v1 import health as health_module
from app.main import create_app


def test_health_returns_200_without_dependencies() -> None:
    app = create_app()
    client = TestClient(app)

    response = client.get("/api/v1/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["app"] == "DSA VIRTUAL LAB"
    assert "environment" in payload
    assert "version" in payload


def test_ready_returns_200_when_postgres_and_redis_are_up(monkeypatch) -> None:
    monkeypatch.setattr(health_module, "check_postgres", lambda _url, _timeout: True)
    monkeypatch.setattr(health_module, "check_redis", lambda _url, _timeout: True)

    client = TestClient(create_app())
    response = client.get("/api/v1/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "checks": {"postgres": "up", "redis": "up"},
    }


def test_ready_returns_503_when_postgres_is_down(monkeypatch) -> None:
    monkeypatch.setattr(health_module, "check_postgres", lambda _url, _timeout: False)
    monkeypatch.setattr(health_module, "check_redis", lambda _url, _timeout: True)

    client = TestClient(create_app())
    response = client.get("/api/v1/ready")

    assert response.status_code == 503
    assert response.json() == {
        "status": "unavailable",
        "checks": {"postgres": "down", "redis": "up"},
    }


def test_ready_returns_503_when_redis_is_down(monkeypatch) -> None:
    monkeypatch.setattr(health_module, "check_postgres", lambda _url, _timeout: True)
    monkeypatch.setattr(health_module, "check_redis", lambda _url, _timeout: False)

    client = TestClient(create_app())
    response = client.get("/api/v1/ready")

    assert response.status_code == 503
    assert response.json() == {
        "status": "unavailable",
        "checks": {"postgres": "up", "redis": "down"},
    }


def test_check_postgres_handles_failure_safely() -> None:
    ok = health_module.check_postgres(
        "postgresql+psycopg://user:supersecret@127.0.0.1:1/nonexistent",
        0.5,
    )
    assert ok is False


def test_check_redis_handles_failure_safely() -> None:
    ok = health_module.check_redis("redis://127.0.0.1:1/0", 0.5)
    assert ok is False


def test_unhandled_exception_returns_generic_500() -> None:
    app = create_app()

    @app.get("/api/v1/boom")
    def boom() -> None:
        raise RuntimeError("sensitive internal detail")

    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/api/v1/boom")

    assert response.status_code == 500
    payload = response.json()
    assert payload["error"]["code"] == "INTERNAL_SERVER_ERROR"
    assert payload["error"]["message"] == "Internal server error"
    assert payload["error"]["request_id"] == response.headers["X-Request-ID"]
    assert "sensitive internal detail" not in response.text
