from types import TracebackType

from sqlalchemy.orm import Session


class UnitOfWork:
    """Explicit single-transaction unit-of-work boundary sharing one SQLAlchemy Session."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def __enter__(self) -> "UnitOfWork":
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        _exc_val: BaseException | None,
        _exc_tb: TracebackType | None,
    ) -> None:
        if exc_type is not None:
            self.db.rollback()
            return
        try:
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise
