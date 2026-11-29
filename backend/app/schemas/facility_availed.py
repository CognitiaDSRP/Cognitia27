from pydantic import BaseModel, ConfigDict, Field
from uuid import UUID


class FacilityAvailedCreate(BaseModel):
    facility_id: int = Field(gt=0)
    user_id: UUID | None = None


class FacilityAvailedResponse(BaseModel):
    id: int
    facility_id: int
    user_id: UUID

    model_config = ConfigDict(from_attributes=True)
