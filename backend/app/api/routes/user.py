from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.api.deps import get_current_user, require_admin
from app.db.database import get_db
from app.models.user import User
from app.models.admin_audit import AdminAuditLog
from app.repositories.user import UserRepository
from app.schemas.user import AdminUserUpdate, UserCreate, UserPrivate, UserPublic, UserRoleUpdate, UserStatusUpdate, UserUpdate

router = APIRouter(prefix="/users", tags=["Users"])


def _private(user: User) -> dict:
    return {"id": user.user_id, "uid": user.uid, "email": user.email, "first_name": user.first_name,
            "last_name": user.last_name, "phone_number": user.phone, "school_name": user.school_name,
            "role": user.role, "account_status": user.account_status}


def _public(user: User) -> dict:
    return {"id": user.user_id, "first_name": user.first_name, "last_name": user.last_name, "role": user.role}


def _audit(db: Session, actor: User, target: User, action: str, changed_fields: list[str]) -> None:
    db.add(AdminAuditLog(actor_user_id=actor.user_id, target_type="user", target_id=str(target.user_id),
                         action=action, changed_fields=changed_fields))


def _protect_last_active_admin(db: Session, target: User) -> None:
    if target.role == "admin" and target.account_status == "active":
        admins = db.scalars(select(User).where(User.role == "admin", User.account_status == "active")
                            .order_by(User.user_id).with_for_update()).all()
        if len(admins) <= 1:
            raise HTTPException(409, "Cannot remove or deactivate the last active admin")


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


@router.post("/", response_model=UserPrivate, status_code=201)
def create_user(data: UserCreate, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    user = User(user_id=data.user_id, uid=data.uid, email=str(data.email).lower(),
                first_name=data.first_name.strip(), last_name=data.last_name.strip(), phone=data.phone,
                university_id=data.university_id, school_name=data.school_name, role="user", account_status="active")
    try:
        db.add(user)
        db.flush()
        _audit(db, admin, user, "user_created", ["first_name", "last_name", "email", "phone", "university_id", "school_name"])
        db.commit()
        db.refresh(user)
        return _private(user)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Identity, email, or university ID is already linked to a user") from exc


@router.get("/", response_model=list[UserPrivate])
def get_users(role: str | None = Query(default=None, pattern="^(user|admin)$"),
              account_status: str | None = Query(default=None, pattern="^(active|inactive)$"),
              search: str | None = Query(default=None, max_length=200),
              limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
              db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    statement = select(User).order_by(User.last_name, User.first_name).limit(limit).offset(offset)
    if role is not None: statement = statement.where(User.role == role)
    if account_status is not None: statement = statement.where(User.account_status == account_status)
    if search:
        pattern = f"%{search.strip()}%"
        statement = statement.where(User.email.ilike(pattern) | User.first_name.ilike(pattern) |
                                   User.last_name.ilike(pattern) | User.university_id.ilike(pattern))
    return [_private(user) for user in db.scalars(statement).all()]


@router.get("/{user_id}", response_model=UserPrivate | UserPublic)
def get_user(user_id: UUID, db: Session = Depends(get_db), current: User = Depends(get_current_user)):
    user = UserRepository(db).get_by_id(user_id)
    if user is None: raise HTTPException(404, "User not found")
    if current.user_id == user_id or current.role == "admin": return _private(user)
    return _public(user)


@router.patch("/{user_id}/role", response_model=UserPrivate)
def update_user_role(user_id: UUID, data: UserRoleUpdate, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    user = UserRepository(db).get_by_id(user_id)
    if user is None: raise HTTPException(404, "User not found")
    if user.role != data.role:
        if data.role != "admin": _protect_last_active_admin(db, user)
        user.role = data.role
        _audit(db, admin, user, "user_role_updated", ["role"])
        db.commit()
        db.refresh(user)
    return _private(user)


@router.patch("/{user_id}", response_model=UserPrivate)
def update_user(user_id: UUID, data: AdminUserUpdate, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    user = UserRepository(db).get_by_id(user_id)
    if user is None: raise HTTPException(404, "User not found")
    changes = data.model_dump(exclude_unset=True)
    db_fields = {"phone_number": "phone"}
    changed = []
    for field, value in changes.items():
        attr = db_fields.get(field, field)
        if getattr(user, attr) != value:
            setattr(user, attr, value)
            changed.append(field)
    if changed:
        try:
            db.flush()
            _audit(db, admin, user, "user_profile_updated", changed)
            db.commit()
            db.refresh(user)
        except IntegrityError as exc:
            db.rollback()
            raise HTTPException(409, "Profile update conflicts with an existing user") from exc
    return _private(user)


@router.patch("/{user_id}/status", response_model=UserPrivate)
def update_user_status(user_id: UUID, data: UserStatusUpdate, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    user = UserRepository(db).get_by_id(user_id)
    if user is None: raise HTTPException(404, "User not found")
    if user.account_status != data.account_status:
        if data.account_status == "inactive": _protect_last_active_admin(db, user)
        user.account_status = data.account_status
        _audit(db, admin, user, "user_status_updated", ["account_status"])
        db.commit()
        db.refresh(user)
    return _private(user)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: UUID, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    user = UserRepository(db).get_by_id(user_id)
    if user is None: raise HTTPException(404, "User not found")
    try:
        _protect_last_active_admin(db, user)
        _audit(db, admin, user, "user_deleted", [])
        db.delete(user)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Cannot delete a user with related registrations, teams, transactions or facility records") from exc
    return Response(status_code=204)
