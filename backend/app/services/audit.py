import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.logging import sanitize_log_payload
from app.models.audit import AuditLog
from app.repositories.audit import AuditRepository


class AuditService:
    """Service for recording sanitized, append-only audit events within the active transaction."""

    def __init__(self, db: Session, *, institution_id: uuid.UUID) -> None:
        self.repo = AuditRepository(db, institution_id=institution_id)

    def record(
        self,
        *,
        actor_user_id: uuid.UUID | None,
        action: str,
        resource_type: str,
        resource_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> AuditLog:
        sanitized = sanitize_log_payload(metadata) if metadata is not None else None
        return self.repo.create_event(
            actor_user_id=actor_user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            metadata_json=sanitized,
        )
