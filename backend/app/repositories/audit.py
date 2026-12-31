import uuid
from typing import Any, Literal

from sqlalchemy import func, select

from app.core.pagination import PaginatedResult, PaginationParams, apply_sorting
from app.models.audit import AuditLog
from app.repositories.base import ScopedRepository


class AuditRepository(ScopedRepository):
    """Append-only tenant-scoped audit repository (no update or delete methods)."""

    def create_event(
        self,
        *,
        actor_user_id: uuid.UUID | None,
        action: str,
        resource_type: str,
        resource_id: str | None = None,
        metadata_json: dict[str, Any] | None = None,
    ) -> AuditLog:
        event = AuditLog(
            institution_id=self.institution_id,
            actor_user_id=actor_user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            metadata_json=metadata_json,
        )
        self.db.add(event)
        self.db.flush()
        return event

    def list_events(
        self,
        pagination: PaginationParams,
        *,
        sort_dir: Literal["asc", "desc"] = "desc",
    ) -> PaginatedResult[AuditLog]:
        base = select(AuditLog).where(AuditLog.institution_id == self.institution_id)
        total = self.db.scalar(select(func.count()).select_from(base.subquery())) or 0
        ordered = apply_sorting(
            base,
            sort_by="occurred_at",
            sort_dir=sort_dir,
            allowed_fields={"occurred_at": AuditLog.occurred_at},
            tie_breaker=AuditLog.id,
        )
        items = list(
            self.db.scalars(ordered.offset(pagination.offset).limit(pagination.page_size)).all()
        )
        return PaginatedResult(
            items=items, total=total, page=pagination.page, page_size=pagination.page_size
        )
