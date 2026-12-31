import uuid
from datetime import datetime
from typing import Literal

from pydantic import Field, field_validator

from app.schemas.common import OrmBaseSchema, StrictBaseSchema


class UserCreate(StrictBaseSchema):
    email: str = Field(
        min_length=5,
        max_length=255,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    )
    full_name: str = Field(min_length=2, max_length=200)
    primary_department_id: uuid.UUID | None = None

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.lower()


class UserStatusUpdate(StrictBaseSchema):
    status: Literal["pending_activation", "active", "suspended", "archived"]
    reason: str | None = Field(default=None, max_length=255)


class UserResponse(OrmBaseSchema):
    """Public/safe user representation (never exposes password_hash or auth secrets)."""

    id: uuid.UUID
    institution_id: uuid.UUID | None
    primary_department_id: uuid.UUID | None
    email: str
    full_name: str
    status: str
    created_at: datetime
    updated_at: datetime


class UserRoleAssign(StrictBaseSchema):
    user_id: uuid.UUID
    role_name: Literal["student", "faculty", "hod", "admin"]
    scope_level: Literal["platform", "institution", "department", "section"]
    department_id: uuid.UUID | None = None


class UserRoleResponse(OrmBaseSchema):
    id: uuid.UUID
    user_id: uuid.UUID
    role_id: uuid.UUID
    role_scope_type: str
    scope_level: str
    institution_id: uuid.UUID | None
    department_id: uuid.UUID | None


class StudentProfileCreate(StrictBaseSchema):
    user_id: uuid.UUID
    register_number: str = Field(min_length=12, max_length=12, pattern=r"^[0-9]{12}$")


class StudentProfileResponse(OrmBaseSchema):
    id: uuid.UUID
    user_id: uuid.UUID
    institution_id: uuid.UUID
    register_number: str


class StaffProfileCreate(StrictBaseSchema):
    user_id: uuid.UUID
    staff_code: str = Field(min_length=6, max_length=7, pattern=r"^(FD|HOD)[0-9]{4}$")

    @field_validator("staff_code", mode="before")
    @classmethod
    def normalize_staff_code(cls, value: str) -> str:
        return value.strip().upper() if isinstance(value, str) else value


class StaffProfileResponse(OrmBaseSchema):
    id: uuid.UUID
    user_id: uuid.UUID
    institution_id: uuid.UUID
    staff_code: str
