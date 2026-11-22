from decimal import Decimal

from sqlalchemy import (
    Integer,
    String,
    Text,
    Numeric,
    CheckConstraint
)

from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Facility(Base):
    __tablename__ = "facilities"

    __table_args__ = (
        CheckConstraint(
            "charges >= 0",
            name="check_facility_charges"
        ),
        CheckConstraint(
            "duration_days > 0",
            name="check_facility_duration"
        ),
        CheckConstraint(
            "length(trim(name)) > 0",
            name="check_facility_name"
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False
    )

    charges: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    duration_days: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )