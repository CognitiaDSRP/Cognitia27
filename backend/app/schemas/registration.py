from pydantic import BaseModel, ConfigDict, Field


class EventRegistrationCreate(BaseModel):
    event_id: int = Field(gt=0)
    user_id: int = Field(gt=0)


class EventRegistrationResponse(BaseModel):
    event_id: int
    user_id: int

    model_config = ConfigDict(from_attributes=True)