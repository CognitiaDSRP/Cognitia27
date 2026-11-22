from sqlalchemy import (
    Integer,
    ForeignKey,
    UniqueConstraint
)

from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Facilities_Availed(Base):
    __tablename__ = "facilities_availed"

    __table_args__ = (
        UniqueConstraint(
            "facility_id",
            "user_id",
            name="uq_facility_user"
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    facility_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("facilities.id"),
        nullable=False
    )

    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id"),
        nullable=False
    )