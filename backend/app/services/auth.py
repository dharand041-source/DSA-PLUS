import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import InvalidLifecycleError, UnauthorizedError
from app.core.security import (
    generate_opaque_token,
    hash_password,
    hmac_digest,
    verify_password,
)
from app.models.auth import UserSession
from app.models.users import User, UserRole
from app.repositories.auth import AuthRepository
from app.repositories.users import UserRepository
from app.schemas.auth import AuthUserResponse, RoleAssignmentSummary
from app.services.audit import AuditService
from app.services.delivery import TokenDeliveryService

_STAFF_ROLES = {"faculty", "hod", "admin"}


@dataclass(frozen=True, slots=True)
class IssuedSession:
    raw_session_token: str
    raw_csrf_token: str
    session: UserSession
    user_payload: AuthUserResponse


@dataclass(frozen=True, slots=True)
class LoginOutcome:
    status: str  # "authenticated" | "mfa_required" | "mfa_enrollment_required"
    issued_session: IssuedSession | None = None
    raw_challenge_token: str | None = None


class AuthService:
    """Core authentication, activation, recovery, and session lifecycle service."""

    def __init__(
        self,
        db: Session,
        settings: Settings,
        *,
        delivery: TokenDeliveryService | None = None,
    ) -> None:
        self.db = db
        self.settings = settings
        self.repo = AuthRepository(db)
        self.delivery = delivery

    def _audit(
        self,
        user: User,
        *,
        action: str,
        resource_type: str,
        resource_id: str | None = None,
        metadata: dict | None = None,
    ) -> None:
        if user.institution_id is not None:
            AuditService(self.db, institution_id=user.institution_id).record(
                actor_user_id=user.id,
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                metadata=metadata,
            )

    def build_user_response(
        self,
        *,
        user: User,
        active_role: tuple[UserRole, str],
        all_roles: list[tuple[UserRole, str]],
        mfa_enabled: bool,
    ) -> AuthUserResponse:
        ur, role_name = active_role
        return AuthUserResponse(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            institution_id=user.institution_id,
            department_id=ur.department_id or user.primary_department_id,
            active_role=RoleAssignmentSummary(
                user_role_id=ur.id,
                role=role_name,
                scope_level=ur.scope_level,
                institution_id=ur.institution_id,
                department_id=ur.department_id,
            ),
            available_roles=[
                RoleAssignmentSummary(
                    user_role_id=item_ur.id,
                    role=item_name,
                    scope_level=item_ur.scope_level,
                    institution_id=item_ur.institution_id,
                    department_id=item_ur.department_id,
                )
                for item_ur, item_name in all_roles
            ],
            mfa_enabled=mfa_enabled,
        )

    def issue_session(
        self,
        *,
        user: User,
        selected_user_role_id: uuid.UUID | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
        fixed_expires_at: datetime | None = None,
    ) -> IssuedSession:
        all_roles = self.repo.get_user_roles(user.id)
        if not all_roles:
            raise UnauthorizedError("Account has no assigned role")

        if selected_user_role_id is not None:
            active_pair = next(
                (pair for pair in all_roles if pair[0].id == selected_user_role_id), None
            )
            if active_pair is None:
                raise UnauthorizedError("Requested role assignment is not held by user")
        else:
            active_pair = all_roles[0]

        now = datetime.now(UTC)
        abs_expires = fixed_expires_at or (
            now + timedelta(hours=self.settings.session_absolute_timeout_hours)
        )
        idle_candidate = now + timedelta(minutes=self.settings.session_idle_timeout_minutes)
        idle_expires = min(idle_candidate, abs_expires)

        raw_session = generate_opaque_token(32)
        raw_csrf = generate_opaque_token(32)
        session_obj = self.repo.create_session(
            user_id=user.id,
            active_user_role_id=active_pair[0].id,
            session_token_hash=hmac_digest(raw_session, self.settings.session_hmac_secret),
            csrf_token_hash=hmac_digest(raw_csrf, self.settings.csrf_hmac_secret),
            expires_at=abs_expires,
            idle_expires_at=idle_expires,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        mfa_cfg = self.repo.get_mfa_config(user.id)
        mfa_enabled = bool(mfa_cfg and mfa_cfg.is_enabled)
        return IssuedSession(
            raw_session_token=raw_session,
            raw_csrf_token=raw_csrf,
            session=session_obj,
            user_payload=self.build_user_response(
                user=user,
                active_role=active_pair,
                all_roles=all_roles,
                mfa_enabled=mfa_enabled,
            ),
        )

    def _requires_staff_mfa(self, roles: list[tuple[UserRole, str]]) -> bool:
        return any(name in _STAFF_ROLES for _ur, name in roles)

    def issue_mfa_challenge(self, *, user: User, purpose: str) -> str:
        raw_challenge = generate_opaque_token(32)
        now = datetime.now(UTC)
        expires_at = now + timedelta(minutes=self.settings.mfa_challenge_ttl_minutes)
        self.repo.create_mfa_challenge(
            user_id=user.id,
            purpose=purpose,
            token_hash=hmac_digest(raw_challenge, self.settings.session_hmac_secret),
            expires_at=expires_at,
            max_attempts=5,
        )
        return raw_challenge

    def login(
        self,
        *,
        identifier: str,
        password: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> LoginOutcome:
        user = self.repo.find_user_for_login(identifier=identifier)
        stored_hash = user.password_hash if user is not None else None
        ok, needs_rehash = verify_password(password, stored_hash)

        if user is None or not ok or user.status != "active":
            raise UnauthorizedError("Invalid credentials")

        if needs_rehash:
            user.password_hash = hash_password(password)
            self.db.flush()

        roles = self.repo.get_user_roles(user.id)
        if not roles:
            raise UnauthorizedError("Invalid credentials")

        if self._requires_staff_mfa(roles):
            mfa_cfg = self.repo.get_mfa_config(user.id)
            purpose = "login_verify" if (mfa_cfg and mfa_cfg.is_enabled) else "enrollment_setup"
            raw_challenge = self.issue_mfa_challenge(user=user, purpose=purpose)
            status_val = (
                "mfa_required" if purpose == "login_verify" else "mfa_enrollment_required"
            )
            self._audit(
                user,
                action=f"auth.{status_val}",
                resource_type="user",
                resource_id=str(user.id),
            )
            return LoginOutcome(status=status_val, raw_challenge_token=raw_challenge)

        issued = self.issue_session(
            user=user,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        self._audit(
            user,
            action="auth.login_succeeded",
            resource_type="user_session",
            resource_id=str(issued.session.id),
        )
        return LoginOutcome(status="authenticated", issued_session=issued)

    def create_activation_token(self, *, user: User) -> str:
        """Issue a 24-hour single-use activation token and deliver out-of-band."""
        if self.delivery is None:
            raise RuntimeError("TokenDeliveryService is required")
        now = datetime.now(UTC)
        self.repo.revoke_unused_account_tokens(user.id, purpose="activation", revoked_at=now)
        raw_token = generate_opaque_token(32)
        self.repo.create_account_token(
            user_id=user.id,
            purpose="activation",
            token_hash=hmac_digest(raw_token, self.settings.session_hmac_secret),
            expires_at=now + timedelta(hours=self.settings.activation_token_ttl_hours),
        )
        self.delivery.deliver_activation_token(recipient_email=user.email, raw_token=raw_token)
        return raw_token

    def activate_account(self, *, raw_token: str, new_password: str) -> tuple[bool, str | None]:
        """Atomically consume activation token, set password, activate user, and handle staff MFA.

        Returns (mfa_enrollment_required, raw_challenge_token_or_none).
        """
        now = datetime.now(UTC)
        token_hash = hmac_digest(raw_token, self.settings.session_hmac_secret)
        tok = self.repo.get_account_token_by_hash_for_update(token_hash)
        if (
            tok is None
            or tok.purpose != "activation"
            or tok.consumed_at is not None
            or tok.revoked_at is not None
            or tok.expires_at <= now
        ):
            raise UnauthorizedError("Invalid or expired activation token")

        user = self.repo.get_user_by_id_for_update(tok.user_id)
        if user is None or user.status != "pending_activation":
            raise InvalidLifecycleError("Account is not eligible for activation")

        user.password_hash = hash_password(new_password)
        user.status = "active"
        tok.consumed_at = now
        self.repo.revoke_unused_account_tokens(user.id, purpose="activation", revoked_at=now)

        if user.institution_id is not None:
            UserRepository(self.db, institution_id=user.institution_id).record_status_history(
                user_id=user.id,
                previous_status="pending_activation",
                new_status="active",
                actor_user_id=user.id,
                reason="Account activated",
            )
        self._audit(
            user, action="auth.account_activated", resource_type="user", resource_id=str(user.id)
        )

        roles = self.repo.get_user_roles(user.id)
        if self._requires_staff_mfa(roles):
            mfa_cfg = self.repo.get_mfa_config(user.id)
            if not (mfa_cfg and mfa_cfg.is_enabled):
                challenge = self.issue_mfa_challenge(user=user, purpose="enrollment_setup")
                return True, challenge
        return False, None

    def request_password_recovery(self, *, identifier: str) -> None:
        """Issue 30-minute recovery token if an eligible active user exists."""
        if self.delivery is None:
            raise RuntimeError("TokenDeliveryService is required")
        try:
            user = self.repo.find_user_for_login(identifier=identifier)
        except Exception:
            return
        if user is None or user.status != "active":
            return

        now = datetime.now(UTC)
        self.repo.revoke_unused_account_tokens(
            user.id, purpose="password_recovery", revoked_at=now
        )
        raw_token = generate_opaque_token(32)
        self.repo.create_account_token(
            user_id=user.id,
            purpose="password_recovery",
            token_hash=hmac_digest(raw_token, self.settings.session_hmac_secret),
            expires_at=now + timedelta(minutes=self.settings.recovery_token_ttl_minutes),
        )
        self.delivery.deliver_password_recovery_token(
            recipient_email=user.email, raw_token=raw_token
        )
        self._audit(
            user,
            action="auth.password_recovery_requested",
            resource_type="user",
            resource_id=str(user.id),
        )

    def reset_password(self, *, raw_token: str, new_password: str) -> None:
        """Consume recovery token, replace password, revoke sessions & challenges, preserve MFA."""
        now = datetime.now(UTC)
        token_hash = hmac_digest(raw_token, self.settings.session_hmac_secret)
        tok = self.repo.get_account_token_by_hash_for_update(token_hash)
        if (
            tok is None
            or tok.purpose != "password_recovery"
            or tok.consumed_at is not None
            or tok.revoked_at is not None
            or tok.expires_at <= now
        ):
            raise UnauthorizedError("Invalid or expired recovery token")

        user = self.repo.get_user_by_id_for_update(tok.user_id)
        if user is None or user.status != "active":
            raise UnauthorizedError("Invalid or expired recovery token")

        user.password_hash = hash_password(new_password)
        tok.consumed_at = now
        self.repo.revoke_unused_account_tokens(
            user.id, purpose="password_recovery", revoked_at=now
        )
        self.repo.revoke_all_user_sessions(user.id, revoked_at=now)
        self.repo.invalidate_user_mfa_challenges(user.id, consumed_at=now)
        self.db.flush()

        self._audit(
            user, action="auth.password_reset", resource_type="user", resource_id=str(user.id)
        )

    def change_password(
        self,
        *,
        user_id: uuid.UUID,
        current_password: str,
        new_password: str,
        current_session_id: uuid.UUID,
    ) -> None:
        user = self.repo.get_user_by_id_for_update(user_id)
        if user is None or user.status != "active":
            raise UnauthorizedError("Invalid credentials")
        ok, _ = verify_password(current_password, user.password_hash)
        if not ok:
            raise UnauthorizedError("Current password is incorrect")

        user.password_hash = hash_password(new_password)
        now = datetime.now(UTC)
        self.repo.revoke_all_user_sessions(user.id, revoked_at=now)
        self.db.flush()
        self._audit(
            user,
            action="auth.password_changed",
            resource_type="user_session",
            resource_id=str(current_session_id),
        )

    def switch_role(
        self,
        *,
        current_session: UserSession,
        target_user_role_id: uuid.UUID,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> IssuedSession:
        """Rotate session to another role held by the user, preserving absolute expiry."""
        now = datetime.now(UTC)
        user = self.repo.get_user_by_id_for_update(current_session.user_id)
        if user is None or user.status != "active":
            raise UnauthorizedError("Account is not active")

        role_pair = self.repo.get_user_role_with_name(user.id, target_user_role_id)
        if role_pair is None:
            raise UnauthorizedError("Role assignment not found for user")

        _ur, role_name = role_pair
        if role_name in _STAFF_ROLES:
            mfa_cfg = self.repo.get_mfa_config(user.id)
            if not (mfa_cfg and mfa_cfg.is_enabled):
                raise UnauthorizedError("MFA enrollment is required for staff roles")

        current_session.revoked_at = now
        self.db.flush()

        issued = self.issue_session(
            user=user,
            selected_user_role_id=target_user_role_id,
            ip_address=ip_address,
            user_agent=user_agent,
            fixed_expires_at=current_session.expires_at,
        )
        self._audit(
            user,
            action="auth.role_switched",
            resource_type="user_session",
            resource_id=str(issued.session.id),
            metadata={"role": role_name},
        )
        return issued

    def logout(self, *, raw_session_token: str) -> None:
        now = datetime.now(UTC)
        token_hash = hmac_digest(raw_session_token, self.settings.session_hmac_secret)
        session_obj = self.repo.get_session_by_hash_for_update(token_hash)
        if session_obj is not None and session_obj.revoked_at is None:
            session_obj.revoked_at = now
            self.db.flush()
            user = self.repo.get_user_by_id_for_update(session_obj.user_id)
            if user is not None:
                self._audit(
                    user,
                    action="auth.logout",
                    resource_type="user_session",
                    resource_id=str(session_obj.id),
                )

    def logout_all(self, *, user_id: uuid.UUID) -> int:
        now = datetime.now(UTC)
        count = self.repo.revoke_all_user_sessions(user_id, revoked_at=now)
        user = self.repo.get_user_by_id_for_update(user_id)
        if user is not None:
            self._audit(
                user, action="auth.logout_all", resource_type="user", resource_id=str(user.id)
            )
        return count
