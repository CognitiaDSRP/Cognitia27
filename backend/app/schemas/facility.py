from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class FacilityCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    charges: Decimal = Field(ge=0)
    description: str | None = None
    duration_days: int = Field(gt=0)


class FacilityUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    charges: Decimal | None = Field(default=None, ge=0)
    description: str | None = None
    duration_days: int | None = Field(default=None, gt=0)


class FacilityResponse(BaseModel):
    id: int
    name: str
    charges: Decimal
    description: str | None
    duration_days: int

    model_config = ConfigDict(from_attributes=True)