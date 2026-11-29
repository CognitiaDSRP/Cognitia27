from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class TeamCreate(BaseModel):
    event_id: int = Field(gt=0)
    leader_id: UUID
    team_name: str = Field(min_length=1, max_length=120)


class TeamUpdate(BaseModel):
    team_name: str | None = Field(default=None, min_length=1, max_length=120)


class TeamJoin(BaseModel):
    join_code: str = Field(min_length=6, max_length=16)


class TeamResponse(BaseModel):
    team_id: int
    event_id: int
    leader_id: UUID
    team_name: str
    join_code: str
    model_config = ConfigDict(from_attributes=True)
