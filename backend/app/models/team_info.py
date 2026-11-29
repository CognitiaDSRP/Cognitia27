from uuid import UUID
from sqlalchemy import Integer, ForeignKey, UniqueConstraint, Uuid, Index
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base


class Team_Info(Base):
    __tablename__ = "team_info"
    __table_args__ = (
        UniqueConstraint("team_id", "user_id", name="uq_team_info"),
        Index("ix_team_info_user_id", "user_id"),
    )

    team_info_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("team.team_id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=False)
