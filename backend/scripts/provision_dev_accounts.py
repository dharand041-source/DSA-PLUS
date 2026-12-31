"""Development-only idempotent synthetic account provisioning CLI.

Strictly disabled when APP_ENV=production. Never stores or commits plaintext passwords,
activation tokens, or TOTP secrets.
"""

import secrets
import sys
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.session import get_session_factory
from app.db.uow import UnitOfWork
from app.models.academic import Department, HodAssignment, Institution
from app.models.users import Role, StaffProfile, StudentProfile, User, UserRole
from app.repositories.membership import MembershipRepository
from app.services.auth import AuthService
from app.services.delivery import InMemoryTokenDeliverySink
from app.services.membership import MembershipCodeService, generate_admin_code


def _ensure_role(db: Session, name: str, scope_type: str) -> Role:
    role = db.scalar(select(Role).where(Role.name == name))
    if role is None:
        role = Role(name=name, scope_type=scope_type, description=f"{name} role")
        db.add(role)
        db.flush()
    return role


def provision_dev_accounts() -> dict[str, dict[str, str]]:
    settings = get_settings()
    if settings.app_env.lower() != "development":
        raise RuntimeError(
            "Synthetic account provisioning is permitted only when APP_ENV=development."
        )

    sink = InMemoryTokenDeliverySink()
    db = get_session_factory()()
    summary: dict[str, dict[str, str]] = {}

    try:
        with UnitOfWork(db):
            # Migrate existing SYNTH institution in-place (preserving UUID) or create SIT
            inst = db.scalar(select(Institution).where(Institution.code.in_(["SIT", "SYNTH"])))
            if inst is None:
                inst = Institution(code="SIT", name="SETHU INSTITUTE OF TECHNOLOGY")
                db.add(inst)
                db.flush()
            else:
                inst.code = "SIT"
                inst.name = "SETHU INSTITUTE OF TECHNOLOGY"
                db.flush()

            dept = db.scalar(
                select(Department).where(
                    Department.institution_id == inst.id, Department.code == "AIDS"
                )
            )
            if dept is None:
                dept = Department(
                    institution_id=inst.id,
                    code="AIDS",
                    name="Artificial Intelligence & Data Science",
                )
                db.add(dept)
                db.flush()
            else:
                dept.name = "Artificial Intelligence & Data Science"
                db.flush()

            r_student = _ensure_role(db, "student", "section")
            r_faculty = _ensure_role(db, "faculty", "section")
            r_hod = _ensure_role(db, "hod", "department")
            r_admin = _ensure_role(db, "admin", "platform")

            auth_svc = AuthService(db, settings, delivery=sink)
            mc_svc = MembershipCodeService(db, institution_id=inst.id)
            mc_repo = MembershipRepository(db, institution_id=inst.id)

            # 1. Synthetic Student (000000000001 / Test Student)
            stu_email = "synth.student@example.test"
            stu = db.scalar(select(User).where(User.email == stu_email))
            if stu is None:
                stu = User(
                    institution_id=inst.id,
                    primary_department_id=dept.id,
                    email=stu_email,
                    full_name="Test Student",
                    status="pending_activation",
                )
                db.add(stu)
                db.flush()
                db.add(
                    StudentProfile(
                        user_id=stu.id,
                        institution_id=inst.id,
                        register_number="000000000001",
                    )
                )
                db.add(
                    UserRole(
                        user_id=stu.id,
                        role_id=r_student.id,
                        role_scope_type="section",
                        scope_level="section",
                        institution_id=inst.id,
                        department_id=dept.id,
                    )
                )
                db.flush()
                tok = auth_svc.create_activation_token(user=stu)
            else:
                stu.full_name = "Test Student"
                tok = ""
            stu_mc = mc_repo.get_by_user_id(stu.id) or mc_svc.allocate_code(
                department_id=dept.id, user_id=stu.id, reason="Initial permanent allocation"
            )
            summary["student (000000000001)"] = {
                "membership_code": stu_mc.code,
                "status": stu.status,
                "token": tok,
            }

            # 2. Synthetic Faculty
            fac_email = "synth.faculty@example.test"
            fac = db.scalar(select(User).where(User.email == fac_email))
            if fac is None:
                fac = User(
                    institution_id=inst.id,
                    primary_department_id=dept.id,
                    email=fac_email,
                    full_name="Synthetic Faculty",
                    status="pending_activation",
                )
                db.add(fac)
                db.flush()
                db.add(
                    StaffProfile(
                        user_id=fac.id,
                        institution_id=inst.id,
                        staff_code="FD0001",
                    )
                )
                db.add(
                    UserRole(
                        user_id=fac.id,
                        role_id=r_faculty.id,
                        role_scope_type="section",
                        scope_level="section",
                        institution_id=inst.id,
                        department_id=dept.id,
                    )
                )
                db.flush()
                fac_tok = auth_svc.create_activation_token(user=fac)
            else:
                fac_tok = ""
            fac_mc = mc_repo.get_by_user_id(fac.id) or mc_svc.allocate_code(
                department_id=dept.id, user_id=fac.id, reason="Initial permanent allocation"
            )
            summary["faculty (FD0001)"] = {
                "membership_code": fac_mc.code,
                "status": fac.status,
                "token": fac_tok,
            }

            # 3. Synthetic HOD
            hod_email = "synth.hod@example.test"
            hod = db.scalar(select(User).where(User.email == hod_email))
            if hod is None:
                hod = User(
                    institution_id=inst.id,
                    primary_department_id=dept.id,
                    email=hod_email,
                    full_name="Synthetic HOD",
                    status="pending_activation",
                )
                db.add(hod)
                db.flush()
                db.add(
                    StaffProfile(
                        user_id=hod.id,
                        institution_id=inst.id,
                        staff_code="HOD0001",
                    )
                )
                db.add(
                    UserRole(
                        user_id=hod.id,
                        role_id=r_hod.id,
                        role_scope_type="department",
                        scope_level="department",
                        institution_id=inst.id,
                        department_id=dept.id,
                    )
                )
                db.add(
                    HodAssignment(
                        institution_id=inst.id,
                        department_id=dept.id,
                        hod_user_id=hod.id,
                        is_active=True,
                        assigned_at=datetime.now(UTC),
                    )
                )
                db.flush()
                hod_tok = auth_svc.create_activation_token(user=hod)
            else:
                hod_tok = ""
            hod_mc = mc_repo.get_by_user_id(hod.id) or mc_svc.allocate_code(
                department_id=dept.id, user_id=hod.id, reason="Initial permanent allocation"
            )
            summary["hod (HOD0001)"] = {
                "membership_code": hod_mc.code,
                "status": hod.status,
                "token": hod_tok,
            }

            # 4. Synthetic Platform Admin
            adm_email = "synth.admin@example.test"
            adm = db.scalar(select(User).where(User.email == adm_email))
            if adm is None:
                adm = User(
                    institution_id=None,
                    primary_department_id=None,
                    email=adm_email,
                    full_name="Synthetic Platform Admin",
                    password_hash=hash_password(secrets.token_urlsafe(24)),
                    admin_code=generate_admin_code(),
                    admin_login_id="ADM0001",
                    status="pending_activation",
                )
                db.add(adm)
                db.flush()
                db.add(
                    UserRole(
                        user_id=adm.id,
                        role_id=r_admin.id,
                        role_scope_type="platform",
                        scope_level="platform",
                        institution_id=None,
                        department_id=None,
                    )
                )
                db.flush()
                adm_tok = auth_svc.create_activation_token(user=adm)
            else:
                if adm.admin_code is None:
                    adm.admin_code = generate_admin_code()
                if adm.admin_login_id is None:
                    adm.admin_login_id = "ADM0001"
                db.flush()
                adm_tok = ""
            summary["admin (ADM0001)"] = {
                "membership_code": adm.admin_code or "",
                "status": adm.status,
                "token": adm_tok,
            }

        return summary
    finally:
        db.close()


if __name__ == "__main__":
    try:
        info = provision_dev_accounts()
    except RuntimeError as exc:
        print(f"Blocked: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc

    print("Synthetic development accounts:")
    for label, data in info.items():
        tok_part = f" | token={data['token']}" if data["token"] else ""
        print(f"  {label}: code={data['membership_code']} | status={data['status']}{tok_part}")
