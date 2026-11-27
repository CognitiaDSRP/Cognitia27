from sqlalchemy import Integer, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class EventRegistration(Base):
    __tablename__ = "event_registrations"

    event_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("events.id"),
        primary_key=True
    )

    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id"),
        primary_key=True
    )