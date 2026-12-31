import re
import uuid
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.academic import FacultyAssignment, HodAssignment, StudentEnrollment
from app.models.auth import (
    AccountToken,
    MfaChallenge,
    StaffMfaConfig,
    StaffRecoveryCode,
    UserSession,
)
from app.models.users import Role, StaffProfile, StudentProfile, User, UserRole
from app.repositories.base import PlatformRepository

_STUDENT_ID_RE = re.compile(r"^[0-9]{12}$")
_STAFF_ID_RE = re.compile(r"^(FD|HOD)[0-9]{4}$")
_ADMIN_ID_RE = re.compile(r"^ADM[0-9]{4}$")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class AuthRepository(PlatformRepository):
    """Repository for authentication, session, token, MFA, and RBAC queries."""

    def __init__(self, db: Session) -> None:
        super().__init__(db)

    def find_user_for_login(self, *, identifier: str) -> User | None:
        """Resolve a globally unique login identifier without institution selection.

        - ^[0-9]{12}$: Student register number
        - ^(FD|HOD)[0-9]{4}$: Faculty or HOD staff code (uppercase)
        - ^ADM[0-9]{4}$: Platform Admin login ID (uppercase)
        - Registered Platform Admin email (institution_id IS NULL + platform admin role)
        """
        raw_trimmed = identifier.strip()
        if not raw_trimmed:
            return None
        cleaned = raw_trimmed.upper()

        if _STUDENT_ID_RE.match(cleaned):
            return self.db.scalar(
                select(User)
                .join(StudentProfile, StudentProfile.user_id == User.id)
                .where(StudentProfile.register_number == cleaned)
            )

        if _STAFF_ID_RE.match(cleaned):
            return self.db.scalar(
                select(User)
                .join(StaffProfile, StaffProfile.user_id == User.id)
                .where(StaffProfile.staff_code == cleaned)
            )

        if _ADMIN_ID_RE.match(cleaned):
            return self.db.scalar(
                select(User)
                .join(UserRole, UserRole.user_id == User.id)
                .join(Role, Role.id == UserRole.role_id)
                .where(
                    User.institution_id.is_(None),
                    User.admin_login_id == cleaned,
                    UserRole.scope_level == "platform",
                    Role.name == "admin",
                )
            )

        if _EMAIL_RE.match(raw_trimmed):
            return self.db.scalar(
                select(User)
                .join(UserRole, UserRole.user_id == User.id)
                .join(Role, Role.id == UserRole.role_id)
                .where(
                    User.institution_id.is_(None),
                    User.email == raw_trimmed.lower(),
                    UserRole.scope_level == "platform",
                    Role.name == "admin",
                )
            )

        return None

    def get_user_by_id_for_update(self, user_id: uuid.UUID) -> User | None:
        return self.db.scalar(select(User).where(User.id == user_id).with_for_update())

    def get_user_roles(self, user_id: uuid.UUID) -> list[tuple[UserRole, str]]:
        stmt = (
            select(UserRole, Role.name)
            .join(Role, Role.id == UserRole.role_id)
            .where(UserRole.user_id == user_id)
            .order_by(Role.name.asc(), UserRole.id.asc())
        )
        return [(row[0], row[1]) for row in self.db.execute(stmt).all()]

    def get_user_role_with_name(
        self, user_id: uuid.UUID, user_role_id: uuid.UUID
    ) -> tuple[UserRole, str] | None:
        stmt = (
            select(UserRole, Role.name)
            .join(Role, Role.id == UserRole.role_id)
            .where(UserRole.user_id == user_id, UserRole.id == user_role_id)
        )
        row = self.db.execute(stmt).first()
        return (row[0], row[1]) if row is not None else None

    def create_session(
        self,
        *,
        user_id: uuid.UUID,
        active_user_role_id: uuid.UUID,
        session_token_hash: str,
        csrf_token_hash: str,
        expires_at: datetime,
        idle_expires_at: datetime,
        ip_address: str | None,
        user_agent: str | None,
    ) -> UserSession:
        session_obj = UserSession(
            user_id=user_id,
            active_user_role_id=active_user_role_id,
            session_token_hash=session_token_hash,
            csrf_token_hash=csrf_token_hash,
            expires_at=expires_at,
            idle_expires_at=idle_expires_at,
            ip_address=ip_address[:64] if ip_address else None,
            user_agent=user_agent[:512] if user_agent else None,
        )
        self.db.add(session_obj)
        self.db.flush()
        return session_obj

    def get_session_by_hash_for_update(self, session_token_hash: str) -> UserSession | None:
        stmt = (
            select(UserSession)
            .where(UserSession.session_token_hash == session_token_hash)
            .with_for_update()
        )
        return self.db.scalar(stmt)

    def revoke_all_user_sessions(self, user_id: uuid.UUID, *, revoked_at: datetime) -> int:
        stmt = (
            update(UserSession)
            .where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
            .values(revoked_at=revoked_at)
        )
        res = self.db.execute(stmt)
        self.db.flush()
        return int(res.rowcount or 0)

    def create_account_token(
        self,
        *,
        user_id: uuid.UUID,
        purpose: str,
        token_hash: str,
        expires_at: datetime,
    ) -> AccountToken:
        tok = AccountToken(
            user_id=user_id,
            purpose=purpose,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        self.db.add(tok)
        self.db.flush()
        return tok

    def get_account_token_by_hash_for_update(self, token_hash: str) -> AccountToken | None:
        stmt = (
            select(AccountToken)
            .where(AccountToken.token_hash == token_hash)
            .with_for_update()
        )
        return self.db.scalar(stmt)

    def revoke_unused_account_tokens(
        self, user_id: uuid.UUID, *, purpose: str, revoked_at: datetime
    ) -> None:
        stmt = (
            update(AccountToken)
            .where(
                AccountToken.user_id == user_id,
                AccountToken.purpose == purpose,
                AccountToken.consumed_at.is_(None),
                AccountToken.revoked_at.is_(None),
            )
            .values(revoked_at=revoked_at)
        )
        self.db.execute(stmt)
        self.db.flush()

    def get_or_create_mfa_config_for_update(self, user_id: uuid.UUID) -> StaffMfaConfig:
        cfg = self.db.scalar(
            select(StaffMfaConfig).where(StaffMfaConfig.user_id == user_id).with_for_update()
        )
        if cfg is None:
            cfg = StaffMfaConfig(user_id=user_id, is_enabled=False)
            self.db.add(cfg)
            self.db.flush()
        return cfg

    def get_mfa_config_for_update(self, user_id: uuid.UUID) -> StaffMfaConfig | None:
        return self.db.scalar(
            select(StaffMfaConfig).where(StaffMfaConfig.user_id == user_id).with_for_update()
        )

    def get_mfa_config(self, user_id: uuid.UUID) -> StaffMfaConfig | None:
        return self.db.scalar(select(StaffMfaConfig).where(StaffMfaConfig.user_id == user_id))

    def create_mfa_challenge(
        self,
        *,
        user_id: uuid.UUID,
        purpose: str,
        token_hash: str,
        expires_at: datetime,
        max_attempts: int = 5,
    ) -> MfaChallenge:
        ch = MfaChallenge(
            user_id=user_id,
            purpose=purpose,
            token_hash=token_hash,
            attempts=0,
            max_attempts=max_attempts,
            expires_at=expires_at,
        )
        self.db.add(ch)
        self.db.flush()
        return ch

    def get_mfa_challenge_by_hash_for_update(self, token_hash: str) -> MfaChallenge | None:
        return self.db.scalar(
            select(MfaChallenge)
            .where(MfaChallenge.token_hash == token_hash)
            .with_for_update()
        )

    def invalidate_user_mfa_challenges(self, user_id: uuid.UUID, *, consumed_at: datetime) -> None:
        stmt = (
            update(MfaChallenge)
            .where(MfaChallenge.user_id == user_id, MfaChallenge.consumed_at.is_(None))
            .values(consumed_at=consumed_at)
        )
        self.db.execute(stmt)
        self.db.flush()

    def replace_recovery_codes(self, user_id: uuid.UUID, code_hashes: list[str]) -> None:
        self.db.execute(
            StaffRecoveryCode.__table__.delete().where(StaffRecoveryCode.user_id == user_id)
        )
        for h in code_hashes:
            self.db.add(StaffRecoveryCode(user_id=user_id, code_hash=h))
        self.db.flush()

    def get_unused_recovery_code_for_update(
        self, user_id: uuid.UUID, code_hash: str
    ) -> StaffRecoveryCode | None:
        stmt = (
            select(StaffRecoveryCode)
            .where(
                StaffRecoveryCode.user_id == user_id,
                StaffRecoveryCode.code_hash == code_hash,
                StaffRecoveryCode.used_at.is_(None),
            )
            .with_for_update()
        )
        return self.db.scalar(stmt)

    # Object-level authorization queries
    def is_faculty_assigned_to_section(
        self, *, user_id: uuid.UUID, institution_id: uuid.UUID, section_id: uuid.UUID
    ) -> bool:
        stmt = select(FacultyAssignment.id).where(
            FacultyAssignment.faculty_user_id == user_id,
            FacultyAssignment.institution_id == institution_id,
            FacultyAssignment.section_id == section_id,
            FacultyAssignment.is_active.is_(True),
        )
        return self.db.scalar(stmt) is not None

    def is_faculty_assigned_to_student(
        self, *, user_id: uuid.UUID, institution_id: uuid.UUID, student_user_id: uuid.UUID
    ) -> bool:
        stmt = (
            select(StudentEnrollment.id)
            .join(
                FacultyAssignment,
                (FacultyAssignment.section_id == StudentEnrollment.section_id)
                & (FacultyAssignment.institution_id == StudentEnrollment.institution_id),
            )
            .where(
                FacultyAssignment.faculty_user_id == user_id,
                FacultyAssignment.institution_id == institution_id,
                FacultyAssignment.is_active.is_(True),
                StudentEnrollment.student_user_id == student_user_id,
                StudentEnrollment.status == "active",
            )
        )
        return self.db.scalar(stmt) is not None

    def is_hod_of_department(
        self, *, user_id: uuid.UUID, institution_id: uuid.UUID, department_id: uuid.UUID
    ) -> bool:
        stmt = select(HodAssignment.id).where(
            HodAssignment.hod_user_id == user_id,
            HodAssignment.institution_id == institution_id,
            HodAssignment.department_id == department_id,
            HodAssignment.is_active.is_(True),
        )
        return self.db.scalar(stmt) is not None
