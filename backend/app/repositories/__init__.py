from app.repositories.academic import AcademicRepository, InstitutionRepository
from app.repositories.audit import AuditRepository
from app.repositories.base import PlatformRepository, ScopedRepository
from app.repositories.membership import MembershipRepository
from app.repositories.users import UserRepository

__all__ = [
    "AcademicRepository",
    "AuditRepository",
    "InstitutionRepository",
    "MembershipRepository",
    "PlatformRepository",
    "ScopedRepository",
    "UserRepository",
]
