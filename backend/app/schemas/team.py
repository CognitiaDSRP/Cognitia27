from pydantic import BaseModel, ConfigDict, Field


class TeamCreate(BaseModel):
    event_id: int = Field(gt=0)
    leader_id: int = Field(gt=0)


class TeamUpdate(BaseModel):
    leader_id: int | None = Field(default=None, gt=0)


class TeamResponse(BaseModel):
    id: int
    event_id: int
    leader_id: int

    model_config = ConfigDict(from_attributes=True)