from uuid import UUID
from sqlalchemy import ForeignKey, Uuid, Index
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base


class Team_Info(Base):
    __tablename__ = "team_info"
    __table_args__ = (
        Index("ix_team_info_user_id", "user_id"),
    )

    team_id: Mapped[int] = mapped_column(ForeignKey("team.team_id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.user_id", ondelete="RESTRICT"), primary_key=True)
