from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import InvalidLifecycleError, UnauthorizedError
from app.core.security import (
    build_totp_provisioning_uri,
    decrypt_totp_secret,
    encrypt_totp_secret,
    generate_recovery_codes,
    generate_totp_qr_svg,
    generate_totp_secret,
    hmac_digest,
    verify_totp_with_replay_check,
)
from app.models.auth import MfaChallenge, StaffMfaConfig
from app.models.users import User
from app.repositories.auth import AuthRepository
from app.services.audit import AuditService


class MfaService:
    """Staff TOTP enrollment, verification, replay protection, and recovery codes."""

    def __init__(self, db: Session, settings: Settings) -> None:
        self.db = db
        self.settings = settings
        self.repo = AuthRepository(db)

    def _audit(self, user: User, *, action: str, resource_id: str) -> None:
        if user.institution_id is not None:
            AuditService(self.db, institution_id=user.institution_id).record(
                actor_user_id=user.id,
                action=action,
                resource_type="staff_mfa",
                resource_id=resource_id,
            )

    def _load_valid_challenge(
        self, raw_challenge_token: str, *, expected_purpose: str
    ) -> tuple[MfaChallenge, User]:
        now = datetime.now(UTC)
        token_hash = hmac_digest(raw_challenge_token, self.settings.session_hmac_secret)
        challenge = self.repo.get_mfa_challenge_by_hash_for_update(token_hash)
        if (
            challenge is None
            or challenge.purpose != expected_purpose
            or challenge.consumed_at is not None
            or challenge.expires_at <= now
            or challenge.attempts >= challenge.max_attempts
        ):
            raise UnauthorizedError("Invalid or expired MFA challenge")

        user = self.repo.get_user_by_id_for_update(challenge.user_id)
        if user is None or user.status != "active":
            raise UnauthorizedError("Account is not active")
        return challenge, user

    def start_enrollment(self, *, raw_challenge_token: str) -> tuple[str, str, str]:
        """Generate pending TOTP secret without overwriting an already-enabled MFA config."""
        challenge, user = self._load_valid_challenge(
            raw_challenge_token, expected_purpose="enrollment_setup"
        )
        cfg = self.repo.get_or_create_mfa_config_for_update(user.id)
        if cfg.is_enabled:
            raise InvalidLifecycleError("MFA is already enabled for this account")

        raw_secret = generate_totp_secret()
        cfg.pending_secret_encrypted = encrypt_totp_secret(
            raw_secret, self.settings.mfa_encryption_key
        )
        self.db.flush()

        uri = build_totp_provisioning_uri(raw_secret, account_label=user.email)
        qr_svg = generate_totp_qr_svg(uri)
        self._audit(user, action="auth.mfa_enroll_started", resource_id=str(challenge.id))
        return raw_secret, uri, qr_svg

    def confirm_enrollment(
        self, *, raw_challenge_token: str, code: str
    ) -> tuple[User, list[str], bool]:
        """Verify pending TOTP code, enable MFA, generate recovery codes, and consume challenge.

        Returns (user, recovery_codes, verified). When verified is False, caller must commit
        the incremented attempt counter before raising UnauthorizedError.
        """
        challenge, user = self._load_valid_challenge(
            raw_challenge_token, expected_purpose="enrollment_setup"
        )
        cfg = self.repo.get_mfa_config_for_update(user.id)
        if cfg is None or cfg.is_enabled or not cfg.pending_secret_encrypted:
            raise InvalidLifecycleError("No pending MFA enrollment found")

        secret = decrypt_totp_secret(cfg.pending_secret_encrypted, self.settings.mfa_encryption_key)
        ok, step = verify_totp_with_replay_check(secret, code, cfg.last_verified_step)
        if not ok or step is None:
            challenge.attempts += 1
            self.db.flush()
            return user, [], False

        now = datetime.now(UTC)
        cfg.totp_secret_encrypted = cfg.pending_secret_encrypted
        cfg.pending_secret_encrypted = None
        cfg.is_enabled = True
        cfg.enrolled_at = now
        cfg.last_verified_at = now
        cfg.last_verified_step = step
        challenge.consumed_at = now

        raw_codes = generate_recovery_codes(8)
        code_hashes = [hmac_digest(c, self.settings.session_hmac_secret) for c in raw_codes]
        self.repo.replace_recovery_codes(user.id, code_hashes)
        self.db.flush()

        self._audit(user, action="auth.mfa_enrolled", resource_id=str(cfg.id))
        return user, raw_codes, True

    def verify_login_totp(
        self, *, raw_challenge_token: str, code: str
    ) -> tuple[User, bool]:
        """Verify TOTP against enabled config with strict replay prevention."""
        challenge, user = self._load_valid_challenge(
            raw_challenge_token, expected_purpose="login_verify"
        )
        cfg: StaffMfaConfig | None = self.repo.get_mfa_config_for_update(user.id)
        if cfg is None or not cfg.is_enabled or not cfg.totp_secret_encrypted:
            raise UnauthorizedError("MFA is not enabled")

        secret = decrypt_totp_secret(cfg.totp_secret_encrypted, self.settings.mfa_encryption_key)
        ok, step = verify_totp_with_replay_check(secret, code, cfg.last_verified_step)
        if not ok or step is None:
            challenge.attempts += 1
            self.db.flush()
            return user, False

        now = datetime.now(UTC)
        cfg.last_verified_at = now
        cfg.last_verified_step = step
        challenge.consumed_at = now
        self.db.flush()

        self._audit(user, action="auth.mfa_verified", resource_id=str(cfg.id))
        return user, True

    def verify_recovery_code(
        self, *, raw_challenge_token: str, recovery_code: str
    ) -> tuple[User, bool]:
        """Verify and atomically consume a single-use staff recovery code."""
        challenge, user = self._load_valid_challenge(
            raw_challenge_token, expected_purpose="login_verify"
        )
        code_hash = hmac_digest(recovery_code.strip().upper(), self.settings.session_hmac_secret)
        rec = self.repo.get_unused_recovery_code_for_update(user.id, code_hash)
        if rec is None:
            challenge.attempts += 1
            self.db.flush()
            return user, False

        now = datetime.now(UTC)
        rec.used_at = now
        challenge.consumed_at = now
        self.db.flush()

        self._audit(user, action="auth.mfa_recovery_used", resource_id=str(rec.id))
        return user, True
