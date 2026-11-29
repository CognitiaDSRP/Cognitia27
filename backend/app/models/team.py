from uuid import UUID
from sqlalchemy import Integer, String, ForeignKey, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base


class Team(Base):
    __tablename__ = "team"
    __table_args__ = (UniqueConstraint("event_id", "leader_id", name="uq_team_event_leader"),)

    team_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.event_id", ondelete="RESTRICT"), nullable=False)
    leader_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=False)
    team_name: Mapped[str] = mapped_column(String(120), nullable=False)
    join_code: Mapped[str] = mapped_column(String(16), nullable=False, unique=True, index=True)
