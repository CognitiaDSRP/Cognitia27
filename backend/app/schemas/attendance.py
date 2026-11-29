from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, Field, field_validator


class AttendanceCheckIn(BaseModel):
    registration_id: int = Field(gt=0)


class AttendanceUndo(BaseModel):
    reason: str = Field(min_length=3, max_length=1000)

    @field_validator("reason", mode="before")
    @classmethod
    def trim_reason(cls, value):
        if isinstance(value, str):
            value = value.strip()
            if len(value) < 3:
                raise ValueError("Undo reason must contain at least 3 non-space characters")
        return value


class AttendanceEntry(BaseModel):
    attendance_id: int | None
    registration_id: int
    event_id: int
    user_id: UUID
    first_name: str
    last_name: str
    email: str
    phone_number: str | None
    university_id: str | None
    registration_status: str
    registration_source: str
    checked_in: bool
    checked_in_at: datetime | None
    checked_in_by: UUID | None


class AttendanceSummary(BaseModel):
    event_id: int
    registered: int
    checked_in: int
    not_checked_in: int
