import secrets
import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, InvalidLifecycleError, NotFoundError
from app.models.users import MembershipCode, MembershipCodeHistory
from app.repositories.academic import AcademicRepository
from app.repositories.membership import MembershipRepository
from app.repositories.users import UserRepository
from app.services.audit import AuditService

_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
_MAX_ALLOCATION_RETRIES = 5


def generate_membership_code(dept_code: str) -> str:
    """Generate a cryptographically random DSA-DEPT-XXXXXX membership code."""
    suffix = "".join(secrets.choice(_CODE_ALPHABET) for _ in range(6))
    return f"DSA-{dept_code.upper()}-{suffix}"


def generate_admin_code() -> str:
    """Generate a cryptographically random DSA-ADM-XXXXXX platform admin identifier."""
    suffix = "".join(secrets.choice(_CODE_ALPHABET) for _ in range(6))
    return f"DSA-ADM-{suffix}"


class MembershipCodeService:
    """Concurrency-safe membership code allocation and lifecycle transitions."""

    def __init__(self, db: Session, *, institution_id: uuid.UUID) -> None:
        self.db = db
        self.institution_id = institution_id
        self.repo = MembershipRepository(db, institution_id=institution_id)
        self.academic_repo = AcademicRepository(db, institution_id=institution_id)
        self.user_repo = UserRepository(db, institution_id=institution_id)
        self.audit = AuditService(db, institution_id=institution_id)

    def allocate_code(
        self,
        *,
        department_id: uuid.UUID,
        user_id: uuid.UUID,
        actor_user_id: uuid.UUID | None = None,
        reason: str | None = None,
        code_generator=generate_membership_code,
    ) -> MembershipCode:
        dept = self.academic_repo.get_department(department_id)
        if dept is None:
            raise NotFoundError("Department not found in institution")

        user = self.user_repo.get_user_by_id(user_id)
        if user is None:
            raise NotFoundError("User not found in institution")

        for _attempt in range(_MAX_ALLOCATION_RETRIES):
            candidate = code_generator(dept.code)
            try:
                with self.db.begin_nested():
                    mc = self.repo.create_code(
                        department_id=department_id,
                        code=candidate,
                        user_id=user_id,
                    )
            except IntegrityError as exc:
                sqlstate = getattr(getattr(exc, "orig", None), "sqlstate", None)
                diag = getattr(getattr(exc, "orig", None), "diag", None)
                constraint = getattr(diag, "constraint_name", "")
                if sqlstate == "23505" and constraint == "uq_membership_codes_code":
                    continue
                raise ConflictError(
                    "User already holds an active or suspended membership code"
                ) from exc

            self.repo.record_history(
                membership_code_id=mc.id,
                department_id=department_id,
                user_id=user_id,
                action="assigned",
                actor_user_id=actor_user_id,
                reason=reason,
            )
            self.audit.record(
                actor_user_id=actor_user_id,
                action="membership_code.allocated",
                resource_type="membership_code",
                resource_id=str(mc.id),
                metadata={"code": mc.code, "department_id": str(department_id)},
            )
            return mc

        raise ConflictError("Unable to allocate unique membership code after bounded retries")

    def suspend_code(
        self,
        *,
        membership_code_id: uuid.UUID,
        actor_user_id: uuid.UUID | None = None,
        reason: str | None = None,
    ) -> MembershipCode:
        mc = self.repo.get_by_id_for_update(membership_code_id)
        if mc is None:
            raise NotFoundError("Membership code not found")
        if mc.status != "active" or mc.current_user_id is None:
            raise InvalidLifecycleError("Only active membership codes can be suspended")

        holder_id = mc.current_user_id
        mc.status = "suspended"
        self.db.flush()

        self.repo.record_history(
            membership_code_id=mc.id,
            department_id=mc.department_id,
            user_id=holder_id,
            action="suspended",
            actor_user_id=actor_user_id,
            reason=reason,
        )
        self.audit.record(
            actor_user_id=actor_user_id,
            action="membership_code.suspended",
            resource_type="membership_code",
            resource_id=str(mc.id),
            metadata={"code": mc.code},
        )
        return mc

    def reactivate_code(
        self,
        *,
        membership_code_id: uuid.UUID,
        actor_user_id: uuid.UUID | None = None,
        reason: str | None = None,
    ) -> MembershipCode:
        mc = self.repo.get_by_id_for_update(membership_code_id)
        if mc is None:
            raise NotFoundError("Membership code not found")
        if mc.status != "suspended":
            raise InvalidLifecycleError("Only suspended membership codes can be reactivated")

        mc.status = "active"
        self.db.flush()

        self.repo.record_history(
            membership_code_id=mc.id,
            department_id=mc.department_id,
            user_id=mc.current_user_id,
            action="reactivated",
            actor_user_id=actor_user_id,
            reason=reason,
        )
        self.audit.record(
            actor_user_id=actor_user_id,
            action="membership_code.reactivated",
            resource_type="membership_code",
            resource_id=str(mc.id),
            metadata={"code": mc.code},
        )
        return mc

    def archive_code(
        self,
        *,
        membership_code_id: uuid.UUID,
        actor_user_id: uuid.UUID | None = None,
        reason: str | None = None,
    ) -> MembershipCode:
        mc = self.repo.get_by_id_for_update(membership_code_id)
        if mc is None:
            raise NotFoundError("Membership code not found")
        if mc.status not in {"active", "suspended"}:
            raise InvalidLifecycleError("Membership code is already archived")

        mc.status = "archived"
        self.db.flush()

        self.repo.record_history(
            membership_code_id=mc.id,
            department_id=mc.department_id,
            user_id=mc.current_user_id,
            action="archived",
            actor_user_id=actor_user_id,
            reason=reason,
        )
        self.audit.record(
            actor_user_id=actor_user_id,
            action="membership_code.archived",
            resource_type="membership_code",
            resource_id=str(mc.id),
            metadata={"code": mc.code},
        )
        return mc

    def reassign_archived_code(
        self,
        *,
        membership_code_id: uuid.UUID,
        department_id: uuid.UUID,
        new_user_id: uuid.UUID,
        actor_user_id: uuid.UUID | None = None,
        reason: str | None = None,
    ) -> MembershipCode:
        raise InvalidLifecycleError(
            "Membership codes are permanent, non-transferable, and cannot be reassigned"
        )

    def list_history(self, membership_code_id: uuid.UUID) -> list[MembershipCodeHistory]:
        return self.repo.list_history(membership_code_id)
