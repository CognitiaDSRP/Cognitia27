from datetime import datetime
from uuid import UUID
from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, Text, UniqueConstraint, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base


class EventAttendance(Base):
    __tablename__ = "event_attendance"
    __table_args__ = (
        UniqueConstraint("registration_id", name="uq_attendance_registration"),
        UniqueConstraint("event_id", "user_id", name="uq_attendance_event_user"),
        CheckConstraint("undone_at IS NULL OR (undone_by IS NOT NULL AND undo_reason IS NOT NULL AND length(trim(undo_reason)) > 0)", name="check_attendance_undo_reason"),
        Index("ix_event_attendance_event_id", "event_id"),
        Index("ix_event_attendance_user_id", "user_id"),
    )

    attendance_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    registration_id: Mapped[int] = mapped_column(ForeignKey("registration.registration_id", ondelete="RESTRICT"), nullable=False)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.event_id", ondelete="RESTRICT"), nullable=False)
    user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=False)
    checked_in_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))
    checked_in_by: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    undone_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    undone_by: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    undo_reason: Mapped[str | None] = mapped_column(Text)
