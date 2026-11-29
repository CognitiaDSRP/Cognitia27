from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.api.deps import get_current_user, require_admin
from app.db.database import get_db
from app.models.user import User
from app.repositories.user import UserRepository
from app.schemas.user import UserPrivate, UserPublic, UserRoleUpdate, UserUpdate

router = APIRouter(prefix="/users", tags=["Users"])


def _private(user: User) -> dict:
    return {"id": user.user_id, "uid": user.uid, "email": user.email, "first_name": user.first_name,
            "last_name": user.last_name, "phone_number": user.phone, "school_name": user.school_name,
            "role": user.role, "account_status": user.account_status}


def _public(user: User) -> dict:
    return {"id": user.user_id, "first_name": user.first_name, "last_name": user.last_name, "role": user.role}


@router.get("/me", response_model=UserPrivate)
def get_profile(user: User = Depends(get_current_user)):
    return _private(user)


@router.patch("/me", response_model=UserPrivate)
def update_profile(data: UserUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if data.phone_number is not None and data.phone_number != data.phone_number.strip():
        raise HTTPException(422, "phone_number must not contain surrounding whitespace")
    if data.school_name is not None and not data.school_name.strip():
        raise HTTPException(422, "school_name cannot be blank")
    try:
        user = UserRepository(db).update(user, data)
        if user.school_name is not None: user.school_name = user.school_name.strip()
        db.commit()
        db.refresh(user)
        return _private(user)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Profile conflicts with an existing user") from exc


@router.get("/", response_model=list[UserPrivate])
def get_users(role: str | None = Query(default=None, pattern="^(user|admin)$"),
              limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
              db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    return [_private(user) for user in UserRepository(db).get_all(role=role, limit=limit, offset=offset)]


@router.get("/{user_id}", response_model=UserPrivate | UserPublic)
def get_user(user_id: UUID, db: Session = Depends(get_db), current: User = Depends(get_current_user)):
    user = UserRepository(db).get_by_id(user_id)
    if user is None: raise HTTPException(404, "User not found")
    if current.user_id == user_id or current.role == "admin": return _private(user)
    return _public(user)


@router.patch("/{user_id}/role", response_model=UserPrivate)
def update_user_role(user_id: UUID, data: UserRoleUpdate, db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    user = UserRepository(db).get_by_id(user_id)
    if user is None: raise HTTPException(404, "User not found")
    user.role = data.role
    db.commit()
    db.refresh(user)
    return _private(user)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: UUID, db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    user = UserRepository(db).get_by_id(user_id)
    if user is None: raise HTTPException(404, "User not found")
    try:
        db.delete(user)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Cannot delete a user with related registrations, teams, transactions or facility records") from exc
    return Response(status_code=204)
