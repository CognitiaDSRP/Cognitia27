from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class TeamInfoCreate(BaseModel):
    team_id: int = Field(gt=0)
    user_id: UUID


class TeamInfoResponse(BaseModel):
    team_id: int
    user_id: UUID
    model_config = ConfigDict(from_attributes=True)
