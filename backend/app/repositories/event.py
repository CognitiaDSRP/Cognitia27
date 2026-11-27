
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.event import Event
from app.schemas.event import EventCreate, EventUpdate


URL_FIELDS = (
    "unstop_url",
    "rulebook_url",
    "poster_url",
    "whatsapp_group_link",
    "whatsapp_qr_url",
)


class EventRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(self, event_data: EventCreate) -> Event:
        data = event_data.model_dump()

        for field in URL_FIELDS:
            if data.get(field) is not None:
                data[field] = str(data[field])

        event = Event(**data)
        self.db.add(event)
        self.db.flush()
        return event

    def get_by_id(self, event_id: int) -> Event | None:
        statement = select(Event).where(Event.id == event_id)
        return self.db.scalar(statement)

    def get_all(self) -> list[Event]:
        statement = select(Event)
        return list(self.db.scalars(statement).all())

    def get_by_category(self, category: str) -> list[Event]:
        statement = select(Event).where(Event.category == category)
        return list(self.db.scalars(statement).all())

    def get_by_status(self, status: str) -> list[Event]:
        statement = select(Event).where(Event.status == status)
        return list(self.db.scalars(statement).all())

    def get_published_events(self) -> list[Event]:
        statement = select(Event).where(Event.status == "published")
        return list(self.db.scalars(statement).all())

    def update(self, event: Event, event_data: EventUpdate) -> Event:
        data = event_data.model_dump(exclude_unset=True)

        for field in URL_FIELDS:
            if field in data and data[field] is not None:
                data[field] = str(data[field])

        for key, value in data.items():
            setattr(event, key, value)

        self.db.flush()
        return event

    def delete(self, event: Event) -> None:
        self.db.delete(event)
        self.db.flush()
