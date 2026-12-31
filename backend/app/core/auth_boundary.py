import uuid
from collections.abc import Callable
from dataclasses import dataclass

from app.core.exceptions import UnauthorizedError


@dataclass(frozen=True, slots=True)
class AuthContext:
    """Verified server-side authentication context (populated in Milestone 5)."""

    user_id: uuid.UUID
    role: str
    institution_id: uuid.UUID | None
    department_id: uuid.UUID | None = None


def require_authenticated_user() -> AuthContext:
    """Fail closed until Milestone 5 server-side session authentication is implemented."""
    raise UnauthorizedError("Authentication required")


def require_roles(*_allowed_roles: str) -> Callable[[], AuthContext]:
    """Fail closed for role-restricted routes until Milestone 5 RBAC is implemented."""

    def _dependency() -> AuthContext:
        raise UnauthorizedError("Authentication required")

    return _dependency
