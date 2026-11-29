from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator


class EventCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    category: str = Field(min_length=1, max_length=50)

    rulebook_url: HttpUrl | None = None
    poster_url: HttpUrl | None = None

    venue: str = Field(min_length=1, max_length=200)

    start_time: datetime | None = None
    end_time: datetime | None = None

    registration_start_date: datetime | None = None
    registration_end_date: datetime | None = None

    min_team_size: int = Field(default=1, ge=1)
    max_team_size: int = Field(default=1, ge=1)

    status: str = "draft"

    whatsapp_group_link: HttpUrl | None = None
    whatsapp_qr_url: HttpUrl | None = None

    fees: Decimal = Field(default = Decimal("0.00"), ge=0)

    @model_validator(mode= "after")
    def validate_event(self):
        if self.min_team_size > self.max_team_size:
            raise ValueError ("Minimum team size cannot exceed maximum team size")

        if self.start_time and self.end_time:
            if self.end_time <= self.start_time:
                raise ValueError("End time must be after start time")

        if self.registration_start_date and self.registration_end_date:
            if self.registration_end_date <= self.registration_start_date:
                raise ValueError("Registration end must be after registration start")


        if self.status not in ["draft", "published", "cancelled", "completed"]:
            raise ValueError("Invalid event status")

        if self.status == "published":
            if not all(
                [
                    self.start_time,
                    self.end_time,
                    self.registration_start_date,
                    self.registration_end_date
                ]
            ):
                raise ValueError("Published events require all schedule dates")
        return self


class EventUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    category: str | None = Field(default=None, min_length=1, max_length=50)

    rulebook_url: HttpUrl | None = None
    poster_url: HttpUrl | None = None

    venue: str | None = Field(default=None, min_length=1, max_length=200)

    start_time: datetime | None = None
    end_time: datetime | None = None

    registration_start_date: datetime | None = None
    registration_end_date: datetime | None = None

    min_team_size: int | None = Field(default=None, ge=1)
    max_team_size: int | None = Field(default=None, ge=1)

    status: str | None = None

    whatsapp_group_link: HttpUrl | None = None
    whatsapp_qr_url: HttpUrl | None = None

    fees: Decimal | None = Field(default=None, ge=0)


class EventResponse(BaseModel):
    event_id: int
    name: str
    description: str | None
    category: str
    rulebook_url: str | None
    poster_url: str | None
    venue: str

    start_time: datetime | None
    end_time: datetime | None
    registration_start_date: datetime | None
    registration_end_date: datetime | None

    min_team_size: int
    max_team_size: int
    status: str

    whatsapp_group_link: str | None
    whatsapp_qr_url: str | None
    fees: Decimal

    model_config = ConfigDict(from_attributes=True)
