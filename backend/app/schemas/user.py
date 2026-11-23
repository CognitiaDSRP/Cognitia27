from pydantic import BaseModel, ConfigDict, Field, EmailStr

class UserCreate(BaseModel):
    unstop_username: str | None = None
    unstop_email: EmailStr | None = None
    phone_number: str = Field(min_length=10, max_length=10)
    college_name: str = Field(min_length=1, max_length=200)

class UserUpdate(BaseModel):
    unstop_username: str | None = None
    unstop_email: EmailStr | None = None
    phone_number: str | None = Field(default= None, min_length=10, max_length=10)
    college_name: str | None = Field(default= None, min_length=10, max_length=200)

class UserResponse(BaseModel):
    id: int
    unstop_username: str|None
    unstop_email: str|None
    phone_number: str
    college_name: str
    account_status: str
    unstop_status: str

    model_config = ConfigDict(from_attributes= True)  
# bcoz of this pydantic construct response from sqlalchemy, without this pydantic expects dictionary-like input rather than attributes from ORM model
