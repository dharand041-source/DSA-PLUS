import uuid

from sqlalchemy.orm import Session

from app.core.exceptions import ForbiddenError, InvalidLifecycleError, NotFoundError
from app.core.pagination import PaginatedResult, PaginationParams
from app.models.users import StaffProfile, StudentProfile, User, UserRole
from app.repositories.users import UserRepository
from app.schemas.users import (
    StaffProfileCreate,
    StudentProfileCreate,
    UserCreate,
    UserRoleAssign,
    UserStatusUpdate,
)
from app.services.audit import AuditService

_VALID_STATUS_TRANSITIONS: dict[str, set[str]] = {
    "pending_activation": {"active", "suspended", "archived"},
    "active": {"suspended", "archived"},
    "suspended": {"active", "archived"},
    "archived": set(),
}


class UserLifecycleService:
    """Service for pending-activation accounts, profiles, role assignments, and status changes."""

    def __init__(self, db: Session, *, institution_id: uuid.UUID) -> None:
        self.db = db
        self.institution_id = institution_id
        self.repo = UserRepository(db, institution_id=institution_id)
        self.audit = AuditService(db, institution_id=institution_id)

    def create_pending_user(
        self, payload: UserCreate, *, actor_user_id: uuid.UUID | None = None
    ) -> User:
        user = self.repo.create_user(
            email=payload.email,
            full_name=payload.full_name,
            primary_department_id=payload.primary_department_id,
        )
        self.repo.record_status_history(
            user_id=user.id,
            previous_status=None,
            new_status=user.status,
            actor_user_id=actor_user_id,
            reason="Initial pending-activation account creation",
        )
        self.audit.record(
            actor_user_id=actor_user_id,
            action="user.created",
            resource_type="user",
            resource_id=str(user.id),
            metadata={"status": user.status},
        )
        return user

    def get_user(self, user_id: uuid.UUID) -> User:
        user = self.repo.get_user_by_id(user_id)
        if user is None:
            raise NotFoundError("User not found")
        return user

    def list_users(
        self, pagination: PaginationParams, *, department_id: uuid.UUID | None = None
    ) -> PaginatedResult[User]:
        return self.repo.list_users(pagination, department_id=department_id)

    def transition_status(
        self,
        *,
        user_id: uuid.UUID,
        payload: UserStatusUpdate,
        actor_user_id: uuid.UUID | None = None,
    ) -> User:
        user = self.get_user(user_id)
        allowed_next = _VALID_STATUS_TRANSITIONS.get(user.status, set())
        if payload.status not in allowed_next:
            raise InvalidLifecycleError(
                f"Cannot transition user from {user.status} to {payload.status}"
            )
        previous = user.status
        user.status = payload.status
        self.db.flush()

        self.repo.record_status_history(
            user_id=user.id,
            previous_status=previous,
            new_status=payload.status,
            actor_user_id=actor_user_id,
            reason=payload.reason,
        )
        self.audit.record(
            actor_user_id=actor_user_id,
            action="user.status_changed",
            resource_type="user",
            resource_id=str(user.id),
            metadata={"previous_status": previous, "new_status": payload.status},
        )
        return user

    def assign_role(
        self,
        payload: UserRoleAssign,
        *,
        actor_user_id: uuid.UUID | None = None,
        allow_admin_escalation: bool = False,
    ) -> UserRole:
        if payload.role_name == "admin" and not allow_admin_escalation:
            raise ForbiddenError("Admin role assignment requires platform-admin authorization")

        user = self.get_user(payload.user_id)
        role = self.repo.get_role_by_name(payload.role_name)
        if role is None:
            raise NotFoundError(f"Role '{payload.role_name}' not found")

        assigned = self.repo.assign_role(
            user_id=user.id,
            role=role,
            scope_level=payload.scope_level,
            department_id=payload.department_id,
        )
        self.audit.record(
            actor_user_id=actor_user_id,
            action="user.role_assigned",
            resource_type="user_role",
            resource_id=str(assigned.id),
            metadata={"role_name": role.name, "scope_level": payload.scope_level},
        )
        return assigned

    def create_student_profile(self, payload: StudentProfileCreate) -> StudentProfile:
        user = self.get_user(payload.user_id)
        return self.repo.create_student_profile(
            user_id=user.id, register_number=payload.register_number
        )

    def create_staff_profile(self, payload: StaffProfileCreate) -> StaffProfile:
        user = self.get_user(payload.user_id)
        return self.repo.create_staff_profile(user_id=user.id, staff_code=payload.staff_code)
