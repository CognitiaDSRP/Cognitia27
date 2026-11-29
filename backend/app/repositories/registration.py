
from sqlalchemy import select
from sqlalchemy.orm import Session
from uuid import UUID

from app.models.registration import EventRegistration
from app.schemas.registration import EventRegistrationCreate


class RegistrationRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        registration_data: EventRegistrationCreate
    ) -> EventRegistration:

        registration = EventRegistration(
            **registration_data.model_dump()
        )

        self.db.add(registration)
        self.db.flush()
        return registration

    def get_all(self) -> list[EventRegistration]:
        statement = select(EventRegistration)
        return list(self.db.scalars(statement).all())

    def get_by_event_and_user(
        self,
        event_id: int,
        user_id: UUID
    ) -> EventRegistration | None:

        statement = select(EventRegistration).where(
            EventRegistration.event_id == event_id,
            EventRegistration.user_id == user_id
        )

        return self.db.scalar(statement)

    def get_by_event(self, event_id: int) -> list[EventRegistration]:
        statement = select(EventRegistration).where(
            EventRegistration.event_id == event_id
        )
        return list(self.db.scalars(statement).all())

    def get_by_user(self, user_id: UUID) -> list[EventRegistration]:
        statement = select(EventRegistration).where(
            EventRegistration.user_id == user_id
        )
        return list(self.db.scalars(statement).all())

    def delete(self, registration: EventRegistration) -> None:
        self.db.delete(registration)
        self.db.flush()
