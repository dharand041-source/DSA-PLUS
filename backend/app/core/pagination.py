from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Select

from app.core.exceptions import AppError


class PaginationParams(BaseModel):
    """Validated pagination parameters (default size 20, max 100)."""

    model_config = ConfigDict(extra="forbid")

    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


@dataclass(slots=True)
class PaginatedResult[T]:
    items: list[T]
    total: int
    page: int
    page_size: int


def apply_sorting(
    stmt: Select[Any],
    *,
    sort_by: str,
    sort_dir: Literal["asc", "desc"],
    allowed_fields: Mapping[str, Any],
    tie_breaker: Any,
) -> Select[Any]:
    """Apply allowlisted column sorting with a deterministic unique tie-breaker."""
    column = allowed_fields.get(sort_by)
    if column is None:
        raise AppError(
            f"Unsupported sort field: {sort_by}",
            code="INVALID_SORT_FIELD",
        )
    primary_order = column.asc() if sort_dir == "asc" else column.desc()
    tie_order = tie_breaker.asc() if sort_dir == "asc" else tie_breaker.desc()
    return stmt.order_by(primary_order, tie_order)
