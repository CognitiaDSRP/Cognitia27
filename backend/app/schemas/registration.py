from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class RegistrationCreate(BaseModel):
    event_id: int = Field(gt=0)


class EventRegistrationCreate(BaseModel):
    event_id: int = Field(gt=0)
    user_id: UUID


class EventRegistrationResponse(BaseModel):
    registration_id: int
    event_id: int
    user_id: UUID
    status: str
    model_config = ConfigDict(from_attributes=True)
