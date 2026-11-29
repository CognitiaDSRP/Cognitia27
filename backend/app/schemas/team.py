from uuid import UUID
from pydantic import AliasChoices, BaseModel, Field, field_validator
from app.schemas.user import UserPublic


class TeamCreate(BaseModel):
    event_id: int = Field(gt=0)
    name: str = Field(min_length=1, max_length=120, validation_alias=AliasChoices("name", "team_name"))

    @field_validator("name", mode="before")
    @classmethod
    def trim_nonblank_name(cls, value):
        if isinstance(value, str):
            value = value.strip()
            if not value:
                raise ValueError("Team name cannot be blank")
        return value


class AdminTeamCreate(TeamCreate):
    leader_id: UUID


class AdminTeamMemberAdd(BaseModel):
    user_id: UUID


class TeamUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120, validation_alias=AliasChoices("name", "team_name"))

    @field_validator("name", mode="before")
    @classmethod
    def trim_nonblank_name(cls, value):
        if isinstance(value, str):
            value = value.strip()
            if not value:
                raise ValueError("Team name cannot be blank")
        return value


class TeamLeaderUpdate(BaseModel):
    leader_id: UUID


class TeamJoin(BaseModel):
    join_code: str = Field(min_length=7, max_length=7, pattern="^[A-HJ-NP-Z2-9]{7}$")


class TeamResponse(BaseModel):
    id: int
    name: str
    join_code: str
    event_id: int
    leader_id: UUID
    min_team_size: int
    max_team_size: int
    members_count: int
    is_valid: bool
    members: list[UserPublic]
