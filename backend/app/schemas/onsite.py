from typing import Literal
from decimal import Decimal
from uuid import UUID
from pydantic import BaseModel, Field, HttpUrl, field_validator
from app.schemas.registration import EventRegistrationResponse


class OnSpotRegistrationCreate(BaseModel):
    event_id: int = Field(gt=0)
    user_id: UUID
    payment_method: Literal["cash", "upi", "card"] | None = None
    payment_reference: str | None = Field(default=None, min_length=1, max_length=100)
    payment_image_url: HttpUrl | None = None

    @field_validator("payment_reference", mode="before")
    @classmethod
    def trim_reference(cls, value):
        return value.strip() if isinstance(value, str) else value


class OnSpotRegistrationResponse(BaseModel):
    registration: EventRegistrationResponse
    transaction_id: int | None
    order_id: str | None
    amount_collected: Decimal
    payment_method: str | None
