import uuid
from typing import Literal

from sqlalchemy import func, select

from app.core.pagination import PaginatedResult, PaginationParams, apply_sorting
from app.models.users import (
    Role,
    StaffProfile,
    StudentProfile,
    User,
    UserRole,
    UserStatusHistory,
)
from app.repositories.base import ScopedRepository


class UserRepository(ScopedRepository):
    """Tenant-scoped repository for users, profiles, roles, and lifecycle history."""

    def create_user(
        self,
        *,
        email: str,
        full_name: str,
        primary_department_id: uuid.UUID | None = None,
    ) -> User:
        user = User(
            institution_id=self.institution_id,
            primary_department_id=primary_department_id,
            email=email.lower(),
            full_name=full_name,
            password_hash=None,
            status="pending_activation",
        )
        self.db.add(user)
        self.db.flush()
        return user

    def get_user_by_id(self, user_id: uuid.UUID) -> User | None:
        return self.db.scalar(
            select(User).where(
                User.id == user_id,
                User.institution_id == self.institution_id,
            )
        )

    def list_users(
        self,
        pagination: PaginationParams,
        *,
        department_id: uuid.UUID | None = None,
        sort_by: str = "created_at",
        sort_dir: Literal["asc", "desc"] = "desc",
    ) -> PaginatedResult[User]:
        base = select(User).where(User.institution_id == self.institution_id)
        if department_id is not None:
            base = base.where(User.primary_department_id == department_id)

        total = self.db.scalar(select(func.count()).select_from(base.subquery())) or 0
        ordered = apply_sorting(
            base,
            sort_by=sort_by,
            sort_dir=sort_dir,
            allowed_fields={
                "created_at": User.created_at,
                "full_name": User.full_name,
                "email": User.email,
                "status": User.status,
            },
            tie_breaker=User.id,
        )
        items = list(
            self.db.scalars(ordered.offset(pagination.offset).limit(pagination.page_size)).all()
        )
        return PaginatedResult(
            items=items, total=total, page=pagination.page, page_size=pagination.page_size
        )

    def get_role_by_name(self, role_name: str) -> Role | None:
        return self.db.scalar(select(Role).where(Role.name == role_name))

    def assign_role(
        self,
        *,
        user_id: uuid.UUID,
        role: Role,
        scope_level: str,
        department_id: uuid.UUID | None,
    ) -> UserRole:
        user_role = UserRole(
            user_id=user_id,
            role_id=role.id,
            role_scope_type=role.scope_type,
            scope_level=scope_level,
            institution_id=None if scope_level == "platform" else self.institution_id,
            department_id=department_id,
        )
        self.db.add(user_role)
        self.db.flush()
        return user_role

    def create_student_profile(
        self, *, user_id: uuid.UUID, register_number: str
    ) -> StudentProfile:
        profile = StudentProfile(
            user_id=user_id,
            institution_id=self.institution_id,
            register_number=register_number,
        )
        self.db.add(profile)
        self.db.flush()
        return profile

    def create_staff_profile(self, *, user_id: uuid.UUID, staff_code: str) -> StaffProfile:
        profile = StaffProfile(
            user_id=user_id,
            institution_id=self.institution_id,
            staff_code=staff_code,
        )
        self.db.add(profile)
        self.db.flush()
        return profile

    def record_status_history(
        self,
        *,
        user_id: uuid.UUID,
        previous_status: str | None,
        new_status: str,
        actor_user_id: uuid.UUID | None = None,
        reason: str | None = None,
    ) -> UserStatusHistory:
        entry = UserStatusHistory(
            user_id=user_id,
            previous_status=previous_status,
            new_status=new_status,
            actor_user_id=actor_user_id,
            reason=reason,
        )
        self.db.add(entry)
        self.db.flush()
        return entry
