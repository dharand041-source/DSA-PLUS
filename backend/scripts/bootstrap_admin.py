"""Operator-only idempotent platform Admin bootstrap CLI."""

import argparse
import getpass
import sys

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.security import hash_password, validate_new_password_policy
from app.db.session import get_session_factory
from app.db.uow import UnitOfWork
from app.models.users import Role, User, UserRole
from app.services.membership import generate_admin_code

_ADMIN_BOOTSTRAP_LOCK_KEY = 842091731


def bootstrap_platform_admin(
    db: Session,
    *,
    email: str,
    full_name: str,
    password: str,
    allow_additional: bool = False,
) -> tuple[bool, str]:
    """Create a platform Admin atomically under a PostgreSQL advisory lock.

    Returns (created, status_message).
    """
    validate_new_password_policy(password)
    normalized_email = email.strip().lower()

    db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": _ADMIN_BOOTSTRAP_LOCK_KEY})

    existing_by_email = db.scalar(select(User).where(User.email == normalized_email))
    if existing_by_email is not None:
        return (
            False,
            f"Account with email {normalized_email} already exists "
            f"(admin_login_id={existing_by_email.admin_login_id}, "
            f"status={existing_by_email.status}); "
            "no changes made. Use password recovery if you need to reset its password.",
        )

    if not allow_additional:
        existing_admin = db.scalar(
            select(User)
            .join(UserRole, UserRole.user_id == User.id)
            .join(Role, Role.id == UserRole.role_id)
            .where(
                User.institution_id.is_(None),
                UserRole.scope_level == "platform",
                Role.name == "admin",
            )
        )
        if existing_admin is not None:
            return (
                False,
                "An initial Platform Admin already exists; pass --allow-additional to add another.",
            )

    admin_role = db.scalar(select(Role).where(Role.name == "admin"))
    if admin_role is None:
        admin_role = Role(
            name="admin",
            scope_type="platform",
            description="Platform technical administrator",
        )
        db.add(admin_role)
        db.flush()

    existing_ids = set(
        db.scalars(select(User.admin_login_id).where(User.admin_login_id.is_not(None))).all()
    )
    next_login_id = next(
        (f"ADM{i:04d}" for i in range(1, 10000) if f"ADM{i:04d}" not in existing_ids),
        None,
    )
    if next_login_id is None:
        raise RuntimeError("Platform Admin login identifier namespace (ADM0001-ADM9999) exhausted")

    user = User(
        institution_id=None,
        primary_department_id=None,
        email=normalized_email,
        full_name=full_name.strip(),
        password_hash=hash_password(password),
        admin_code=generate_admin_code(),
        admin_login_id=next_login_id,
        status="active",
    )
    db.add(user)
    db.flush()

    db.add(
        UserRole(
            user_id=user.id,
            role_id=admin_role.id,
            role_scope_type="platform",
            scope_level="platform",
            institution_id=None,
            department_id=None,
        )
    )
    db.flush()
    return (
        True,
        f"Platform Admin created (admin_login_id={next_login_id}). "
        "TOTP enrollment is required on first sign-in.",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Bootstrap platform Admin account")
    parser.add_argument("--email", required=True, help="Platform Admin email address")
    parser.add_argument("--full-name", required=True, help="Platform Admin full name")
    parser.add_argument(
        "--allow-additional",
        action="store_true",
        help="Allow creating an additional platform Admin when one already exists",
    )
    args = parser.parse_args()

    pw1 = getpass.getpass("Enter initial Admin password (12-128 chars): ")
    pw2 = getpass.getpass("Confirm initial Admin password: ")
    if pw1 != pw2:
        print("Error: passwords do not match.", file=sys.stderr)
        return 1

    db = get_session_factory()()
    try:
        with UnitOfWork(db):
            _created, msg = bootstrap_platform_admin(
                db,
                email=args.email,
                full_name=args.full_name,
                password=pw1,
                allow_additional=args.allow_additional,
            )
        print(msg)
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
