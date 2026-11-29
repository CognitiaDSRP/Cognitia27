from uuid import UUID
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app.models.user import User
from app.schemas.user import UserUpdate


class UserRepository:
    def __init__(self, db: Session): self.db = db
    def get_by_id(self, user_id: UUID) -> User | None: return self.db.get(User, user_id)
    def get_by_email(self, email: str) -> User | None: return self.db.scalar(select(User).where(func.lower(User.email) == email.lower()))
    def get_by_uid(self, uid: str) -> User | None: return self.db.scalar(select(User).where(User.uid == uid))
    def get_all(self, *, role: str | None = None, limit: int = 20, offset: int = 0) -> list[User]:
        statement = select(User).order_by(User.last_name, User.first_name).limit(limit).offset(offset)
        if role is not None: statement = statement.where(User.role == role)
        return list(self.db.scalars(statement).all())
    def create(self, *, user_id: UUID, uid: str, email: str, first_name: str, last_name: str) -> User:
        user = User(user_id=user_id, uid=uid, email=email, first_name=first_name, last_name=last_name)
        self.db.add(user)
        self.db.flush()
        return user
    def update(self, user: User, data: UserUpdate) -> User:
        for key, value in data.model_dump(exclude_unset=True).items():
            setattr(user, "phone" if key == "phone_number" else key, value)
        self.db.flush()
        return user
