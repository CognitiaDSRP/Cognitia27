from pydantic import BaseModel, ConfigDict, Field


class FacilityAvailedCreate(BaseModel):
    facility_id: int = Field(gt=0)
    user_id: int = Field(gt=0)


class FacilityAvailedResponse(BaseModel):
    id: int
    facility_id: int
    user_id: int

    model_config = ConfigDict(from_attributes=True)