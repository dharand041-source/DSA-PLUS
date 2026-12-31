import uuid
from datetime import datetime

from pydantic import Field

from app.schemas.common import OrmBaseSchema, StrictBaseSchema


class MembershipCodeAllocate(StrictBaseSchema):
    department_id: uuid.UUID
    user_id: uuid.UUID
    reason: str | None = Field(default=None, max_length=255)


class MembershipCodeTransition(StrictBaseSchema):
    reason: str | None = Field(default=None, max_length=255)


class MembershipCodeReassign(StrictBaseSchema):
    department_id: uuid.UUID
    new_user_id: uuid.UUID
    reason: str | None = Field(default=None, max_length=255)


class MembershipCodeResponse(OrmBaseSchema):
    id: uuid.UUID
    institution_id: uuid.UUID
    department_id: uuid.UUID
    code: str
    status: str
    current_user_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime


class MembershipCodeHistoryResponse(OrmBaseSchema):
    id: uuid.UUID
    membership_code_id: uuid.UUID
    institution_id: uuid.UUID
    department_id: uuid.UUID
    user_id: uuid.UUID
    action: str
    actor_user_id: uuid.UUID | None
    reason: str | None
    occurred_at: datetime
