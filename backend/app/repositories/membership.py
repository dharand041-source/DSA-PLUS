import uuid

from sqlalchemy import select

from app.models.users import MembershipCode, MembershipCodeHistory
from app.repositories.base import ScopedRepository


class MembershipRepository(ScopedRepository):
    """Tenant-scoped repository for membership codes and ownership history."""

    def create_code(
        self, *, department_id: uuid.UUID, code: str, user_id: uuid.UUID
    ) -> MembershipCode:
        entry = MembershipCode(
            institution_id=self.institution_id,
            department_id=department_id,
            code=code,
            status="active",
            current_user_id=user_id,
        )
        self.db.add(entry)
        self.db.flush()
        return entry

    def get_by_id_for_update(self, membership_code_id: uuid.UUID) -> MembershipCode | None:
        return self.db.scalar(
            select(MembershipCode)
            .where(
                MembershipCode.id == membership_code_id,
                MembershipCode.institution_id == self.institution_id,
            )
            .with_for_update()
        )

    def get_by_id(self, membership_code_id: uuid.UUID) -> MembershipCode | None:
        return self.db.scalar(
            select(MembershipCode).where(
                MembershipCode.id == membership_code_id,
                MembershipCode.institution_id == self.institution_id,
            )
        )

    def get_by_user_id(self, user_id: uuid.UUID) -> MembershipCode | None:
        return self.db.scalar(
            select(MembershipCode).where(
                MembershipCode.current_user_id == user_id,
                MembershipCode.institution_id == self.institution_id,
            )
        )

    def record_history(
        self,
        *,
        membership_code_id: uuid.UUID,
        department_id: uuid.UUID,
        user_id: uuid.UUID,
        action: str,
        actor_user_id: uuid.UUID | None = None,
        reason: str | None = None,
    ) -> MembershipCodeHistory:
        history = MembershipCodeHistory(
            membership_code_id=membership_code_id,
            institution_id=self.institution_id,
            department_id=department_id,
            user_id=user_id,
            action=action,
            actor_user_id=actor_user_id,
            reason=reason,
        )
        self.db.add(history)
        self.db.flush()
        return history

    def list_history(self, membership_code_id: uuid.UUID) -> list[MembershipCodeHistory]:
        return list(
            self.db.scalars(
                select(MembershipCodeHistory)
                .where(
                    MembershipCodeHistory.membership_code_id == membership_code_id,
                    MembershipCodeHistory.institution_id == self.institution_id,
                )
                .order_by(MembershipCodeHistory.occurred_at.asc(), MembershipCodeHistory.id.asc())
            ).all()
        )
