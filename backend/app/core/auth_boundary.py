import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import constant_time_equals, hmac_digest
from app.db.session import get_db
from app.models.auth import UserSession
from app.repositories.auth import AuthRepository


@dataclass(frozen=True, slots=True)
class AuthContext:
    """Verified server-side authentication and authorization context."""

    user_id: uuid.UUID
    session_id: uuid.UUID
    active_user_role_id: uuid.UUID
    role: str
    scope_level: str
    institution_id: uuid.UUID | None
    department_id: uuid.UUID | None
    email: str
    full_name: str
    mfa_enabled: bool


def verify_origin_header(request: Request, settings: Settings) -> None:
    """Enforce explicit trusted Origin/Referer on state-changing requests."""
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return
    origin = request.headers.get("Origin")
    if origin:
        if origin not in settings.allowed_origins:
            raise ForbiddenError("Untrusted request origin")
        return
    referer = request.headers.get("Referer")
    if referer:
        if not any(
            referer.startswith(f"{allowed}/") or referer == allowed
            for allowed in settings.allowed_origins
        ):
            raise ForbiddenError("Untrusted request referer")
        return


def verify_csrf_for_session(
    request: Request, session_obj: UserSession, settings: Settings
) -> None:
    """Verify session-bound CSRF token and trusted Origin on state-changing requests."""
    verify_origin_header(request, settings)
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return
    raw_csrf = request.headers.get("X-CSRF-Token")
    if not raw_csrf:
        raise ForbiddenError("CSRF token required")
    presented_hash = hmac_digest(raw_csrf, settings.csrf_hmac_secret)
    if not constant_time_equals(presented_hash, session_obj.csrf_token_hash):
        raise ForbiddenError("Invalid CSRF token")


def require_authenticated_user(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthContext:
    """Resolve and validate opaque HttpOnly session cookie against PostgreSQL."""
    raw_token = request.cookies.get(settings.session_cookie_name)
    if not raw_token:
        raise UnauthorizedError("Authentication required")

    token_hash = hmac_digest(raw_token, settings.session_hmac_secret)
    repo = AuthRepository(db)
    session_obj = repo.get_session_by_hash_for_update(token_hash)
    now = datetime.now(UTC)

    if (
        session_obj is None
        or session_obj.revoked_at is not None
        or session_obj.expires_at <= now
        or session_obj.idle_expires_at <= now
    ):
        raise UnauthorizedError("Session is invalid or expired")

    verify_csrf_for_session(request, session_obj, settings)

    user = repo.get_user_by_id_for_update(session_obj.user_id)
    if user is None or user.status != "active":
        session_obj.revoked_at = now
        db.commit()
        raise UnauthorizedError("Account is not active")

    role_pair = repo.get_user_role_with_name(user.id, session_obj.active_user_role_id)
    if role_pair is None:
        session_obj.revoked_at = now
        db.commit()
        raise UnauthorizedError("Assigned role is no longer valid")

    user_role, role_name = role_pair
    mfa_cfg = repo.get_mfa_config(user.id)
    mfa_enabled = bool(mfa_cfg and mfa_cfg.is_enabled)
    if role_name in {"faculty", "hod", "admin"} and not mfa_enabled:
        raise UnauthorizedError("MFA enrollment is required")

    remaining_idle = session_obj.idle_expires_at - now
    if remaining_idle < timedelta(minutes=settings.session_renew_threshold_minutes):
        new_idle = min(
            now + timedelta(minutes=settings.session_idle_timeout_minutes),
            session_obj.expires_at,
        )
        session_obj.idle_expires_at = new_idle
        session_obj.last_seen_at = now
        db.commit()

    return AuthContext(
        user_id=user.id,
        session_id=session_obj.id,
        active_user_role_id=user_role.id,
        role=role_name,
        scope_level=user_role.scope_level,
        institution_id=user_role.institution_id,
        department_id=user_role.department_id or user.primary_department_id,
        email=user.email,
        full_name=user.full_name,
        mfa_enabled=mfa_enabled,
    )


def require_roles(*allowed_roles: str) -> Callable[..., AuthContext]:
    """Fail-closed role dependency enforcing verified server-side role membership."""

    def _dependency(
        ctx: Annotated[AuthContext, Depends(require_authenticated_user)],
    ) -> AuthContext:
        if ctx.role not in allowed_roles:
            raise ForbiddenError("Insufficient role permissions")
        return ctx

    return _dependency


class AuthorizationPolicy:
    """Centralized object-level and tenant-level authorization checks."""

    @staticmethod
    def ensure_institution_access(ctx: AuthContext, target_institution_id: uuid.UUID) -> None:
        if ctx.role == "admin" and ctx.scope_level == "platform":
            return
        if ctx.institution_id != target_institution_id:
            raise ForbiddenError("Cross-institution access denied")

    @staticmethod
    def ensure_student_self(ctx: AuthContext, target_student_user_id: uuid.UUID) -> None:
        if ctx.role == "student" and ctx.user_id != target_student_user_id:
            raise ForbiddenError("Students may only access their own records")

    @staticmethod
    def ensure_hod_department(
        db: Session,
        ctx: AuthContext,
        *,
        institution_id: uuid.UUID,
        department_id: uuid.UUID,
    ) -> None:
        AuthorizationPolicy.ensure_institution_access(ctx, institution_id)
        if ctx.role == "admin" and ctx.scope_level == "platform":
            return
        if ctx.role != "hod" or not AuthRepository(db).is_hod_of_department(
            user_id=ctx.user_id, institution_id=institution_id, department_id=department_id
        ):
            raise ForbiddenError("HOD department authorization required")

    @staticmethod
    def ensure_faculty_section(
        db: Session,
        ctx: AuthContext,
        *,
        institution_id: uuid.UUID,
        section_id: uuid.UUID,
    ) -> None:
        AuthorizationPolicy.ensure_institution_access(ctx, institution_id)
        if ctx.role == "admin" and ctx.scope_level == "platform":
            return
        if ctx.role != "faculty" or not AuthRepository(db).is_faculty_assigned_to_section(
            user_id=ctx.user_id, institution_id=institution_id, section_id=section_id
        ):
            raise ForbiddenError("Faculty section assignment required")

    @staticmethod
    def ensure_faculty_student(
        db: Session,
        ctx: AuthContext,
        *,
        institution_id: uuid.UUID,
        student_user_id: uuid.UUID,
    ) -> None:
        AuthorizationPolicy.ensure_institution_access(ctx, institution_id)
        if ctx.role == "admin" and ctx.scope_level == "platform":
            return
        if ctx.role != "faculty" or not AuthRepository(db).is_faculty_assigned_to_student(
            user_id=ctx.user_id,
            institution_id=institution_id,
            student_user_id=student_user_id,
        ):
            raise ForbiddenError("Faculty assignment to student's section required")
