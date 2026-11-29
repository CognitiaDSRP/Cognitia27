from uuid import UUID
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class UserCreate(BaseModel):
    first_name: str = Field(default="", max_length=100)
    last_name: str = Field(default="", max_length=100)
    phone: str | None = Field(default=None, max_length=30)
    email: EmailStr
    university_id: str | None = Field(default=None, max_length=100)
    school_name: str | None = Field(default=None, max_length=200)


class UserUpdate(BaseModel):
    phone_number: str = Field(min_length=10, max_length=10, pattern=r"^\d{10}$")
    school_name: str = Field(min_length=1, max_length=200)

    @field_validator("phone_number", "school_name", mode="before")
    @classmethod
    def trim_profile_fields(cls, value):
        return value.strip() if isinstance(value, str) else value


class UserRoleUpdate(BaseModel):
    role: str = Field(pattern="^(user|admin)$")


class UserPrivate(BaseModel):
    id: UUID
    uid: str | None
    email: EmailStr
    first_name: str
    last_name: str
    phone_number: str | None
    school_name: str | None
    role: str
    account_status: str


class UserPublic(BaseModel):
    id: UUID
    first_name: str
    last_name: str
    role: str


class UserResponse(UserPrivate):
    pass


class GoogleAuthRequest(BaseModel):
    id_token: str = Field(min_length=20)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserPrivate
