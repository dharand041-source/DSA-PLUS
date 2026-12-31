import uuid
from datetime import datetime
from typing import Any

from app.schemas.common import OrmBaseSchema


class AuditLogResponse(OrmBaseSchema):
    id: uuid.UUID
    institution_id: uuid.UUID | None
    actor_user_id: uuid.UUID | None
    action: str
    resource_type: str
    resource_id: str | None
    metadata_json: dict[str, Any] | None
    occurred_at: datetime
