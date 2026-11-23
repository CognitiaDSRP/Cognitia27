from pydantic import BaseModel, ConfigDict, Field


class TeamInfoCreate(BaseModel):
    team_id: int = Field(gt=0)
    user_id: int = Field(gt=0)


class TeamInfoResponse(BaseModel):
    id: int
    team_id: int
    user_id: int

    model_config = ConfigDict(from_attributes=True)