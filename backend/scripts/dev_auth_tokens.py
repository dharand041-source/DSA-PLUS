"""Development-only CLI for inspecting synthetic accounts and issuing local auth tokens.

Strictly disabled when APP_ENV=production. Never logs or commits tokens to repository files.
"""

import argparse
import sys

from sqlalchemy import select

from app.core.config import get_settings
from app.db.session import get_session_factory
from app.db.uow import UnitOfWork
from app.models.users import MembershipCode, StaffProfile, StudentProfile, User
from app.services.auth import AuthService
from app.services.delivery import InMemoryTokenDeliverySink


def _find_user(db, identifier: str) -> User | None:
    cleaned = identifier.strip()
    user = db.scalar(select(User).where(User.email == cleaned.lower()))
    if user is not None:
        return user
    user = db.scalar(select(User).where(User.admin_login_id == cleaned.upper()))
    if user is not None:
        return user
    user = db.scalar(
        select(User)
        .join(StudentProfile, StudentProfile.user_id == User.id)
        .where(StudentProfile.register_number == cleaned)
    )
    if user is not None:
        return user
    return db.scalar(
        select(User)
        .join(StaffProfile, StaffProfile.user_id == User.id)
        .where(StaffProfile.staff_code == cleaned.upper())
    )


def main() -> int:
    settings = get_settings()
    if settings.app_env.lower() != "development":
        print(
            "Blocked: dev_auth_tokens is permitted only when APP_ENV=development.",
            file=sys.stderr,
        )
        return 1

    parser = argparse.ArgumentParser(description="Local dev account token helper")
    parser.add_argument("--status", action="store_true", help="List synthetic account statuses")
    parser.add_argument(
        "--reissue-activation",
        metavar="IDENTIFIER",
        help="Reissue a 24h activation token for a pending_activation account",
    )
    parser.add_argument(
        "--recovery",
        metavar="IDENTIFIER",
        help="Issue a 30m password recovery token for an active account",
    )
    args = parser.parse_args()

    db = get_session_factory()()
    sink = InMemoryTokenDeliverySink()
    try:
        if args.status:
            users = list(db.scalars(select(User).order_by(User.email.asc())).all())
            for u in users:
                mc = db.scalar(
                    select(MembershipCode).where(MembershipCode.current_user_id == u.id)
                )
                stu = db.scalar(select(StudentProfile).where(StudentProfile.user_id == u.id))
                stf = db.scalar(select(StaffProfile).where(StaffProfile.user_id == u.id))
                login_id = (
                    stu.register_number
                    if stu is not None
                    else (stf.staff_code if stf is not None else (u.admin_login_id or u.email))
                )
                code_str = mc.code if mc else (u.admin_code or "none")
                print(
                    f"login_id={login_id} | email={u.email} | "
                    f"status={u.status} | permanent_code={code_str}"
                )
            return 0

        if args.reissue_activation:
            with UnitOfWork(db):
                u = _find_user(db, args.reissue_activation)
                if u is None or u.status != "pending_activation":
                    print("Account not found or not pending_activation.", file=sys.stderr)
                    return 1
                tok = AuthService(db, settings, delivery=sink).create_activation_token(user=u)
                print(f"Activation token for {u.email} (valid 24h): {tok}")
            return 0

        if args.recovery:
            with UnitOfWork(db):
                u = _find_user(db, args.recovery)
                if u is None or u.status != "active":
                    print("Account not found or not active.", file=sys.stderr)
                    return 1
                AuthService(db, settings, delivery=sink).request_password_recovery(
                    identifier=args.recovery
                )
                if sink.records:
                    print(
                        f"Recovery token for {u.email} (valid 30m): {sink.records[-1].raw_token}"
                    )
            return 0

        parser.print_help()
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
