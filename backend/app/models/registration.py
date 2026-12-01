from uuid import UUID
from sqlalchemy import Integer, String, ForeignKey, UniqueConstraint, Uuid, CheckConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base


class EventRegistration(Base):
    __tablename__ = "registration"
    __table_args__ = (
        UniqueConstraint("event_id", "user_id", name="uq_registration_event_user"),
        CheckConstraint("status IN ('awaiting_verification', 'verified', 'rejected')", name="check_registration_status"),
        CheckConstraint("source IN ('online', 'admin', 'onsite')", name="check_registration_source"),
    )

    registration_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.event_id", ondelete="RESTRICT"), nullable=False)
    user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="awaiting_verification", server_default="awaiting_verification")
    source: Mapped[str] = mapped_column(String(20), nullable=False, default="online", server_default="online")
