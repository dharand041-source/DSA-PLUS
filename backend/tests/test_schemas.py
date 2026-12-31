import uuid
from datetime import UTC, date, datetime

import pytest
from pydantic import ValidationError

from app.models.users import User
from app.schemas.academic import AcademicYearCreate, DepartmentCreate, SemesterCreate
from app.schemas.users import UserCreate, UserResponse


def test_strict_schemas_reject_unexpected_fields() -> None:
    with pytest.raises(ValidationError):
        DepartmentCreate(code="AIDS", name="AI & DS", unexpected_admin_flag=True)  # type: ignore[call-arg]

    with pytest.raises(ValidationError):
        UserCreate(email="user@example.test", full_name="Test User", role="admin")  # type: ignore[call-arg]


def test_academic_year_and_semester_validation() -> None:
    with pytest.raises(ValidationError):
        AcademicYearCreate(
            label="2026-2027",
            start_date=date(2027, 5, 1),
            end_date=date(2026, 7, 1),
        )

    with pytest.raises(ValidationError):
        SemesterCreate(
            department_id=uuid.uuid4(),
            academic_year_id=uuid.uuid4(),
            year_of_study_id=uuid.uuid4(),
            year_number=2,
            semester_number=1,
        )


def test_user_response_excludes_password_hash_and_secrets() -> None:
    user = User(
        id=uuid.uuid4(),
        institution_id=uuid.uuid4(),
        primary_department_id=None,
        email="student@example.test",
        full_name="Synthetic Student",
        password_hash="$argon2id$v=19$m=65536,t=3,p=4$secret_hash",
        status="active",
    )
    user.created_at = datetime.now(UTC)
    user.updated_at = datetime.now(UTC)

    serialized = UserResponse.model_validate(user).model_dump()
    assert "password_hash" not in serialized
    assert "secret_hash" not in str(serialized)
    assert serialized["email"] == "student@example.test"
