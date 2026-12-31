import uuid

from sqlalchemy.orm import Session


class ScopedRepository:
    """Base repository enforcing explicit tenant (institution/department) scope."""

    def __init__(
        self,
        db: Session,
        *,
        institution_id: uuid.UUID,
        department_id: uuid.UUID | None = None,
        require_department: bool = False,
    ) -> None:
        if institution_id is None:
            raise ValueError("institution_id is required for tenant-scoped queries.")
        if require_department and department_id is None:
            raise ValueError("department_id is required for department-scoped queries.")
        self.db = db
        self.institution_id = institution_id
        self.department_id = department_id


class PlatformRepository:
    """Explicit marker base for Admin-only platform-wide queries."""

    def __init__(self, db: Session) -> None:
        self.db = db
