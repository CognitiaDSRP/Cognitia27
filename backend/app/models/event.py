from decimal import Decimal
from datetime import datetime


from sqlalchemy import (
    String,
    Integer,
    Text,
    DateTime,
    Numeric,
    CheckConstraint,
    text
)


from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Event(Base):
    __tablename__ = "events"

    __table_args__ = (

        CheckConstraint(
            "status IN('draft' , 'published' , 'cancelled' , 'completed')",
            name = "check_event_status"
        ),

        CheckConstraint(
            "min_team_size >=1 AND max_team_size >= min_team_size",
            name = "check_event_team_size"
        ),

        CheckConstraint(
            "end_time IS NULL OR start_time IS NULL OR end_time > start_time",
            name = "check_event_dates"
        ),

        CheckConstraint(
            "registration_end IS NULL OR registration_start IS NULL OR registration_end > registration_start",
            name="check_registration_dates"
        ),

        CheckConstraint(
            "fees >= 0",
            name="check_event_fees"
        ),

        CheckConstraint(
            """
            status != 'published'
            OR (
                start_time IS NOT NULL
                AND end_time IS NOT NULL
                AND registration_start IS NOT NULL
                AND registration_end IS NOT NULL
            )
            """,
            name="check_published_event_schedule"
        ),

        CheckConstraint(
            "length(trim(name)) > 0",
            name="check_event_name"
        ),

        CheckConstraint(
            "length(trim(venue)) > 0",
            name="check_event_venue"
        ),

        CheckConstraint(
            "length(trim(category)) > 0",
            name="check_event_category"
        ),
    )


        # PRIMARY KEY

    id: Mapped[int] = mapped_column(
            Integer,
            primary_key =True
    )

    name: Mapped[str] = mapped_column(  # means a non-optional Python string
        String(200),
        nullable= False
    )

    description: Mapped[str | None] = mapped_column(  # means the Python value can also be None
        Text,
        nullable=True
    )

    category: Mapped[str] = mapped_column(
        String(50),
        nullable= False
    )

    # EXTERNAL LINKS AND MEDIA

    unstop_url: Mapped[str|None] = mapped_column(
        String(500),
        nullable= True
    )

    rulebook_url: Mapped[str|None] = mapped_column(
        String(500),
        nullable= True
    )

    poster_url: Mapped[str|None] = mapped_column(
        String(500),
        nullable = True
    )

    whatsapp_group_link: Mapped[str|None] = mapped_column(
        String(500),
        nullable= True
    )

        # VENUE AND SCHEDULE

    venue: Mapped[str] = mapped_column(
        String(200),
        nullable=False
    )

    start_time: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    end_time: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    registration_start: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    registration_end: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

        # TEAM CONFIGURATION

    min_team_size: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        server_default=text("1")
    )

    max_team_size: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        server_default=text("1")
    )

        # WHATSAPP QR CODE

    whatsapp_qr_url: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True
    )

        # EVENT FEES

    fees: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),   #Numeric(10, 2) is the PostgreSQL monetary-value-friendly type.
        nullable=False,
        default=0,
        server_default=text("0")
    )

        # EVENT STATUS

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="draft",
        server_default=text("'draft'")
    )

