from uuid import UUID
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserCreate(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    phone: str | None = Field(default=None, max_length=30)
    email: EmailStr
    university_id: str | None = Field(default=None, max_length=100)
    school_name: str | None = Field(default=None, max_length=200)


class UserUpdate(BaseModel):
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    phone: str | None = Field(default=None, max_length=30)
    university_id: str | None = Field(default=None, max_length=100)
    school_name: str | None = Field(default=None, max_length=200)


class UserResponse(BaseModel):
    user_id: UUID
    first_name: str
    last_name: str
    phone: str | None
    email: EmailStr
    university_id: str | None
    school_name: str | None
    model_config = ConfigDict(from_attributes=True)
