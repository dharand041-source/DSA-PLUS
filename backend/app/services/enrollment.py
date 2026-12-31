import uuid
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.models.academic import FacultyAssignment, HodAssignment, StudentEnrollment
from app.repositories.academic import AcademicRepository
from app.schemas.academic import (
    FacultyAssignmentCreate,
    HodAssignmentCreate,
    StudentEnrollmentCreate,
)
from app.services.audit import AuditService


class EnrollmentService:
    """Service for student term enrollments, progression, faculty, and HOD assignments."""

    def __init__(self, db: Session, *, institution_id: uuid.UUID) -> None:
        self.db = db
        self.institution_id = institution_id
        self.repo = AcademicRepository(db, institution_id=institution_id)
        self.audit = AuditService(db, institution_id=institution_id)

    def enroll_student(
        self,
        payload: StudentEnrollmentCreate,
        *,
        actor_user_id: uuid.UUID | None = None,
    ) -> StudentEnrollment:
        enrollment = self.repo.create_enrollment(
            department_id=payload.department_id,
            academic_year_id=payload.academic_year_id,
            semester_id=payload.semester_id,
            section_id=payload.section_id,
            student_user_id=payload.student_user_id,
            status=payload.status,
        )
        self.audit.record(
            actor_user_id=actor_user_id,
            action="enrollment.created",
            resource_type="student_enrollment",
            resource_id=str(enrollment.id),
            metadata={"semester_id": str(payload.semester_id), "status": payload.status},
        )
        return enrollment

    def progress_student(
        self,
        *,
        current_semester_id: uuid.UUID,
        next_enrollment: StudentEnrollmentCreate,
        actor_user_id: uuid.UUID | None = None,
    ) -> StudentEnrollment:
        prior = self.repo.get_active_enrollment_for_semester(
            student_user_id=next_enrollment.student_user_id,
            semester_id=current_semester_id,
        )
        if prior is not None:
            self.repo.complete_enrollment(prior)

        created = self.repo.create_enrollment(
            department_id=next_enrollment.department_id,
            academic_year_id=next_enrollment.academic_year_id,
            semester_id=next_enrollment.semester_id,
            section_id=next_enrollment.section_id,
            student_user_id=next_enrollment.student_user_id,
            status="active",
        )
        self.audit.record(
            actor_user_id=actor_user_id,
            action="enrollment.progressed",
            resource_type="student_enrollment",
            resource_id=str(created.id),
            metadata={
                "from_semester_id": str(current_semester_id),
                "to_semester_id": str(next_enrollment.semester_id),
            },
        )
        return created

    def assign_faculty(
        self,
        payload: FacultyAssignmentCreate,
        *,
        actor_user_id: uuid.UUID | None = None,
    ) -> FacultyAssignment:
        assignment = self.repo.create_faculty_assignment(
            department_id=payload.department_id,
            academic_year_id=payload.academic_year_id,
            section_id=payload.section_id,
            faculty_user_id=payload.faculty_user_id,
            is_active=payload.is_active,
        )
        self.audit.record(
            actor_user_id=actor_user_id,
            action="faculty.assigned",
            resource_type="faculty_assignment",
            resource_id=str(assignment.id),
            metadata={"section_id": str(payload.section_id)},
        )
        return assignment

    def assign_hod(
        self,
        payload: HodAssignmentCreate,
        *,
        actor_user_id: uuid.UUID | None = None,
    ) -> HodAssignment:
        prior_hod = self.repo.get_active_hod_assignment(department_id=payload.department_id)
        if prior_hod is not None:
            prior_hod.is_active = False
            prior_hod.ended_at = datetime.now(UTC)
            self.db.flush()

        assignment = self.repo.create_hod_assignment(
            department_id=payload.department_id,
            hod_user_id=payload.hod_user_id,
        )
        self.audit.record(
            actor_user_id=actor_user_id,
            action="hod.assigned",
            resource_type="hod_assignment",
            resource_id=str(assignment.id),
            metadata={"department_id": str(payload.department_id)},
        )
        return assignment
