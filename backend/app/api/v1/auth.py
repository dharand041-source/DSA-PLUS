from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.core.auth_boundary import (
    AuthContext,
    require_authenticated_user,
    verify_origin_header,
)
from app.core.config import Settings, get_settings
from app.core.exceptions import UnauthorizedError
from app.core.rate_limit import RedisRateLimiter, extract_client_ip
from app.core.security import hmac_digest, sha256_key_part
from app.db.session import get_db
from app.db.uow import UnitOfWork
from app.repositories.auth import AuthRepository
from app.schemas.auth import (
    ActivateAccountRequest,
    ActivateAccountResponse,
    AuthUserResponse,
    LoginRequest,
    LoginResponse,
    MessageResponse,
    MfaCodeVerifyRequest,
    MfaEnrollConfirmResponse,
    MfaEnrollStartResponse,
    MfaRecoveryVerifyRequest,
    PasswordChangeRequest,
    PasswordForgotRequest,
    PasswordResetRequest,
    RoleSwitchRequest,
)
from app.services.auth import AuthService, IssuedSession
from app.services.delivery import TokenDeliveryService, UnconfiguredTokenDeliveryService
from app.services.mfa import MfaService

router = APIRouter(prefix="/auth", tags=["auth"])


def get_token_delivery() -> TokenDeliveryService:
    """Default fail-closed delivery dependency (overridden in tests)."""
    return UnconfiguredTokenDeliveryService()


def _set_session_cookies(
    response: Response, issued: IssuedSession, settings: Settings
) -> None:
    max_age_abs = settings.session_absolute_timeout_hours * 3600
    response.set_cookie(
        key=settings.session_cookie_name,
        value=issued.raw_session_token,
        httponly=True,
        secure=settings.effective_cookie_secure,
        samesite="lax",
        path="/",
        max_age=max_age_abs,
    )
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=issued.raw_csrf_token,
        httponly=False,
        secure=settings.effective_cookie_secure,
        samesite="lax",
        path="/",
        max_age=max_age_abs,
    )


def _set_mfa_challenge_cookie(
    response: Response, raw_challenge_token: str, settings: Settings
) -> None:
    response.set_cookie(
        key=settings.mfa_challenge_cookie_name,
        value=raw_challenge_token,
        httponly=True,
        secure=settings.effective_cookie_secure,
        samesite="lax",
        path="/",
        max_age=settings.mfa_challenge_ttl_minutes * 60,
    )


def _clear_auth_cookies(response: Response, settings: Settings) -> None:
    for name in (
        settings.session_cookie_name,
        settings.csrf_cookie_name,
        settings.mfa_challenge_cookie_name,
    ):
        response.delete_cookie(key=name, path="/")


def _clear_mfa_challenge_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(key=settings.mfa_challenge_cookie_name, path="/")


def _require_challenge_cookie(request: Request, settings: Settings) -> str:
    raw = request.cookies.get(settings.mfa_challenge_cookie_name)
    if not raw:
        raise UnauthorizedError("MFA challenge cookie is required")
    return raw


@router.post("/login", response_model=LoginResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> LoginResponse:
    verify_origin_header(request, settings)
    ip = extract_client_ip(request, settings)
    limiter = RedisRateLimiter(settings)
    limiter.check_and_increment(
        f"rl:login:ip:{sha256_key_part(ip)}", limit=20, window_seconds=900
    )
    acct_key = payload.identifier.strip().upper()
    limiter.check_and_increment(
        f"rl:login:acct:{sha256_key_part(acct_key)}", limit=5, window_seconds=900
    )

    user_agent = request.headers.get("User-Agent")
    with UnitOfWork(db):
        outcome = AuthService(db, settings).login(
            identifier=payload.identifier,
            password=payload.password,
            ip_address=ip,
            user_agent=user_agent,
        )

    if outcome.status == "authenticated" and outcome.issued_session is not None:
        _clear_mfa_challenge_cookie(response, settings)
        _set_session_cookies(response, outcome.issued_session, settings)
        return LoginResponse(
            status="authenticated",
            user=outcome.issued_session.user_payload,
            csrf_token=outcome.issued_session.raw_csrf_token,
        )

    if outcome.raw_challenge_token is not None:
        _set_mfa_challenge_cookie(response, outcome.raw_challenge_token, settings)
    return LoginResponse(status=outcome.status)  # type: ignore[arg-type]


@router.get("/me", response_model=LoginResponse)
def get_current_user(
    request: Request,
    ctx: Annotated[AuthContext, Depends(require_authenticated_user)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> LoginResponse:
    repo = AuthRepository(db)
    user = repo.get_user_by_id_for_update(ctx.user_id)
    if user is None:
        raise UnauthorizedError("Authentication required")
    all_roles = repo.get_user_roles(user.id)
    active_pair = next((p for p in all_roles if p[0].id == ctx.active_user_role_id), None)
    if active_pair is None:
        raise UnauthorizedError("Authentication required")
    payload: AuthUserResponse = AuthService(db, settings).build_user_response(
        user=user,
        active_role=active_pair,
        all_roles=all_roles,
        mfa_enabled=ctx.mfa_enabled,
    )
    return LoginResponse(
        status="authenticated",
        user=payload,
        csrf_token=request.cookies.get(settings.csrf_cookie_name),
    )


@router.post("/logout", response_model=MessageResponse)
def logout(
    request: Request,
    response: Response,
    ctx: Annotated[AuthContext, Depends(require_authenticated_user)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> MessageResponse:
    raw_token = request.cookies.get(settings.session_cookie_name)
    if raw_token:
        with UnitOfWork(db):
            AuthService(db, settings).logout(raw_session_token=raw_token)
    _clear_auth_cookies(response, settings)
    return MessageResponse(message="Signed out")


@router.post("/logout-all", response_model=MessageResponse)
def logout_all(
    response: Response,
    ctx: Annotated[AuthContext, Depends(require_authenticated_user)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> MessageResponse:
    with UnitOfWork(db):
        AuthService(db, settings).logout_all(user_id=ctx.user_id)
    _clear_auth_cookies(response, settings)
    return MessageResponse(message="All sessions revoked")


@router.post("/role-switch", response_model=LoginResponse)
def switch_role(
    payload: RoleSwitchRequest,
    request: Request,
    response: Response,
    ctx: Annotated[AuthContext, Depends(require_authenticated_user)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> LoginResponse:
    raw_token = request.cookies.get(settings.session_cookie_name)
    if not raw_token:
        raise UnauthorizedError("Authentication required")
    token_hash = hmac_digest(raw_token, settings.session_hmac_secret)
    ip = extract_client_ip(request, settings)
    user_agent = request.headers.get("User-Agent")

    with UnitOfWork(db):
        repo = AuthRepository(db)
        session_obj = repo.get_session_by_hash_for_update(token_hash)
        if session_obj is None:
            raise UnauthorizedError("Session is invalid or expired")
        issued = AuthService(db, settings).switch_role(
            current_session=session_obj,
            target_user_role_id=payload.user_role_id,
            ip_address=ip,
            user_agent=user_agent,
        )

    _set_session_cookies(response, issued, settings)
    return LoginResponse(
        status="authenticated",
        user=issued.user_payload,
        csrf_token=issued.raw_csrf_token,
    )


@router.post("/activate", response_model=ActivateAccountResponse)
def activate_account(
    payload: ActivateAccountRequest,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ActivateAccountResponse:
    verify_origin_header(request, settings)
    ip = extract_client_ip(request, settings)
    limiter = RedisRateLimiter(settings)
    limiter.check_and_increment(
        f"rl:activate:ip:{sha256_key_part(ip)}", limit=5, window_seconds=900
    )
    limiter.check_and_increment(
        f"rl:activate:tok:{sha256_key_part(payload.token)}", limit=5, window_seconds=900
    )

    with UnitOfWork(db):
        mfa_required, challenge = AuthService(db, settings).activate_account(
            raw_token=payload.token, new_password=payload.new_password
        )

    if mfa_required and challenge is not None:
        _set_mfa_challenge_cookie(response, challenge, settings)
        return ActivateAccountResponse(
            status="mfa_enrollment_required",
            message="Account activated. Complete staff TOTP enrollment to sign in.",
        )
    return ActivateAccountResponse(
        status="activated",
        message="Account activated successfully. You may now sign in.",
    )


@router.post("/password/change", response_model=MessageResponse)
def change_password(
    payload: PasswordChangeRequest,
    request: Request,
    response: Response,
    ctx: Annotated[AuthContext, Depends(require_authenticated_user)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> MessageResponse:
    ip = extract_client_ip(request, settings)
    limiter = RedisRateLimiter(settings)
    limiter.check_and_increment(
        f"rl:pwchange:user:{sha256_key_part(str(ctx.user_id))}", limit=5, window_seconds=900
    )
    limiter.check_and_increment(
        f"rl:pwchange:ip:{sha256_key_part(ip)}", limit=10, window_seconds=900
    )

    with UnitOfWork(db):
        AuthService(db, settings).change_password(
            user_id=ctx.user_id,
            current_password=payload.current_password,
            new_password=payload.new_password,
            current_session_id=ctx.session_id,
        )
    _clear_auth_cookies(response, settings)
    return MessageResponse(message="Password changed. Please sign in again.")


@router.post(
    "/password/forgot",
    response_model=MessageResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def forgot_password(
    payload: PasswordForgotRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    delivery: Annotated[TokenDeliveryService, Depends(get_token_delivery)],
) -> MessageResponse:
    verify_origin_header(request, settings)
    ip = extract_client_ip(request, settings)
    limiter = RedisRateLimiter(settings)
    limiter.check_and_increment(
        f"rl:pwforgot:ip:{sha256_key_part(ip)}", limit=5, window_seconds=900
    )
    acct_key = payload.identifier.strip().upper()
    limiter.check_and_increment(
        f"rl:pwforgot:acct:{sha256_key_part(acct_key)}", limit=5, window_seconds=900
    )

    with UnitOfWork(db):
        AuthService(db, settings, delivery=delivery).request_password_recovery(
            identifier=payload.identifier
        )
    return MessageResponse(
        message="If an eligible active account exists, recovery instructions have been issued."
    )


@router.post("/password/reset", response_model=MessageResponse)
def reset_password(
    payload: PasswordResetRequest,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> MessageResponse:
    verify_origin_header(request, settings)
    ip = extract_client_ip(request, settings)
    limiter = RedisRateLimiter(settings)
    limiter.check_and_increment(
        f"rl:pwreset:ip:{sha256_key_part(ip)}", limit=5, window_seconds=900
    )
    limiter.check_and_increment(
        f"rl:pwreset:tok:{sha256_key_part(payload.token)}", limit=5, window_seconds=900
    )

    with UnitOfWork(db):
        AuthService(db, settings).reset_password(
            raw_token=payload.token, new_password=payload.new_password
        )
    _clear_auth_cookies(response, settings)
    return MessageResponse(message="Password has been reset. Please sign in.")


@router.post("/mfa/enroll", response_model=MfaEnrollStartResponse)
def mfa_enroll_start(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> MfaEnrollStartResponse:
    verify_origin_header(request, settings)
    raw_challenge = _require_challenge_cookie(request, settings)
    ip = extract_client_ip(request, settings)
    RedisRateLimiter(settings).check_and_increment(
        f"rl:mfa_enroll:ip:{sha256_key_part(ip)}", limit=10, window_seconds=900
    )

    with UnitOfWork(db):
        manual_key, uri, qr_svg = MfaService(db, settings).start_enrollment(
            raw_challenge_token=raw_challenge
        )
    return MfaEnrollStartResponse(
        manual_key=manual_key, provisioning_uri=uri, qr_svg=qr_svg
    )


@router.post("/mfa/enroll/confirm", response_model=MfaEnrollConfirmResponse)
def mfa_enroll_confirm(
    payload: MfaCodeVerifyRequest,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> MfaEnrollConfirmResponse:
    verify_origin_header(request, settings)
    raw_challenge = _require_challenge_cookie(request, settings)
    ip = extract_client_ip(request, settings)
    limiter = RedisRateLimiter(settings)
    limiter.check_and_increment(
        f"rl:mfa_confirm:ip:{sha256_key_part(ip)}", limit=15, window_seconds=900
    )
    limiter.check_and_increment(
        f"rl:mfa_confirm:ch:{sha256_key_part(raw_challenge)}", limit=5, window_seconds=300
    )

    user_agent = request.headers.get("User-Agent")
    with UnitOfWork(db):
        user, recovery_codes, verified = MfaService(db, settings).confirm_enrollment(
            raw_challenge_token=raw_challenge, code=payload.code
        )
        if not verified:
            # Commit incremented attempt count before raising 401
            pass
        else:
            issued = AuthService(db, settings).issue_session(
                user=user, ip_address=ip, user_agent=user_agent
            )

    if not verified:
        raise UnauthorizedError("Invalid TOTP verification code")

    _clear_mfa_challenge_cookie(response, settings)
    _set_session_cookies(response, issued, settings)
    return MfaEnrollConfirmResponse(
        status="authenticated",
        user=issued.user_payload,
        csrf_token=issued.raw_csrf_token,
        recovery_codes=recovery_codes,
    )


@router.post("/mfa/verify", response_model=LoginResponse)
def mfa_verify(
    payload: MfaCodeVerifyRequest,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> LoginResponse:
    verify_origin_header(request, settings)
    raw_challenge = _require_challenge_cookie(request, settings)
    ip = extract_client_ip(request, settings)
    limiter = RedisRateLimiter(settings)
    limiter.check_and_increment(
        f"rl:mfa_verify:ip:{sha256_key_part(ip)}", limit=15, window_seconds=900
    )
    limiter.check_and_increment(
        f"rl:mfa_verify:ch:{sha256_key_part(raw_challenge)}", limit=5, window_seconds=300
    )

    user_agent = request.headers.get("User-Agent")
    with UnitOfWork(db):
        user, verified = MfaService(db, settings).verify_login_totp(
            raw_challenge_token=raw_challenge, code=payload.code
        )
        if verified:
            issued = AuthService(db, settings).issue_session(
                user=user, ip_address=ip, user_agent=user_agent
            )

    if not verified:
        raise UnauthorizedError("Invalid TOTP verification code")

    _clear_mfa_challenge_cookie(response, settings)
    _set_session_cookies(response, issued, settings)
    return LoginResponse(
        status="authenticated",
        user=issued.user_payload,
        csrf_token=issued.raw_csrf_token,
    )


@router.post("/mfa/recovery", response_model=LoginResponse)
def mfa_recovery_verify(
    payload: MfaRecoveryVerifyRequest,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> LoginResponse:
    verify_origin_header(request, settings)
    raw_challenge = _require_challenge_cookie(request, settings)
    ip = extract_client_ip(request, settings)
    limiter = RedisRateLimiter(settings)
    limiter.check_and_increment(
        f"rl:mfa_rec:ip:{sha256_key_part(ip)}", limit=15, window_seconds=900
    )
    limiter.check_and_increment(
        f"rl:mfa_rec:ch:{sha256_key_part(raw_challenge)}", limit=5, window_seconds=300
    )

    user_agent = request.headers.get("User-Agent")
    with UnitOfWork(db):
        user, verified = MfaService(db, settings).verify_recovery_code(
            raw_challenge_token=raw_challenge, recovery_code=payload.recovery_code
        )
        if verified:
            issued = AuthService(db, settings).issue_session(
                user=user, ip_address=ip, user_agent=user_agent
            )

    if not verified:
        raise UnauthorizedError("Invalid recovery code")

    _clear_mfa_challenge_cookie(response, settings)
    _set_session_cookies(response, issued, settings)
    return LoginResponse(
        status="authenticated",
        user=issued.user_payload,
        csrf_token=issued.raw_csrf_token,
    )
