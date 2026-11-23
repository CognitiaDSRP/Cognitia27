from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User
from app.schemas.user import UserCreate, UserUpdate

class UserRepository:
    def __init__(self, db:Session):
        self.db = db


    # CREATE
    def create(self, user_data: UserCreate) -> User:
        user = User(**user_data.model_dump())

        self.db.add(user)
        self.db.flush()

        return user

    # READ BY ID
    def get_by_id(self, user_id: int) -> User | None:
        statement = select(User).where(User.id == user_id)

        return self.db.scalar(statement)

    # READ ALL
    def get_all(self) -> list[User]:
        statement = select(User)

        return list(self.db.scalars(statement).all())

    # READ BY EMAIL
    def get_by_email(self, email: str) -> User | None:
        statement = select(User).where (User.unstop_email == email)

        return self.db.scalar(statement)

    # UPDATE
    def update(self, user: User, user_data: UserUpdate) -> User:
        update_data = user_data.model_dump(exclude_unset= True)

        for key, value in update_data.items():
            setattr(user, key, value)

        self.db.flush()

        return user

    # DELETE
    def delete(self, user: User) -> None:
        self.db.delete(user)
        self.db.flush()

