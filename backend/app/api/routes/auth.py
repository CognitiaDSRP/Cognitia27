from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.api.deps import get_current_user
from app.core.security import create_access_token, exchange_google_token_for_supabase_user, verify_google_token
from app.core.config import settings
from app.db.database import get_db
from app.models.user import User
from app.repositories.user import UserRepository
from app.schemas.user import GoogleAuthRequest, TokenResponse, UserPrivate

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.get("/config")
def auth_config():
    if not settings.GOOGLE_CLIENT_ID:
        raise HTTPException(503, "Google sign-in is not configured")
    return {"google_client_id": settings.GOOGLE_CLIENT_ID}


def _private(user: User) -> dict:
    return {"id": user.user_id, "uid": user.uid, "email": user.email, "first_name": user.first_name,
            "last_name": user.last_name, "phone_number": user.phone, "school_name": user.school_name,
            "role": user.role, "account_status": user.account_status}


@router.post("/google", response_model=TokenResponse)
def google_login(data: GoogleAuthRequest, db: Session = Depends(get_db)):
    google = verify_google_token(data.id_token)
    auth_user = exchange_google_token_for_supabase_user(data.id_token)
    email = str(auth_user.get("email") or google["email"]).lower()
    if email != str(google["email"]).lower():
        raise HTTPException(401, "Google and Supabase identities do not match")
    user_id = UUID(str(auth_user["id"]))
    repo = UserRepository(db)
    user = repo.get_by_uid(str(google["sub"])) or repo.get_by_email(email)
    if user is not None and user.user_id != user_id:
        raise HTTPException(409, "Account identity conflicts with the Supabase Auth user")
    if user is None:
        full_name = google.get("name", "")
        user = repo.create(user_id=user_id, uid=str(google["sub"]), email=email,
                           first_name=google.get("given_name") or (full_name.split(" ", 1)[0] if full_name else ""),
                           last_name=google.get("family_name") or (full_name.split(" ", 1)[1] if " " in full_name else ""))
    else:
        user.uid = str(google["sub"])
        user.email = email
        user.first_name = google.get("given_name") or user.first_name
        user.last_name = google.get("family_name") or user.last_name
    if user.account_status != "active":
        db.rollback()
        raise HTTPException(403, "Account is inactive")
    try:
        db.commit()
        db.refresh(user)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Google account is already linked to another profile") from exc
    return {"access_token": create_access_token(str(user.user_id), user.email, user.role), "token_type": "bearer", "user": _private(user)}


@router.get("/me", response_model=UserPrivate)
def auth_me(user: User = Depends(get_current_user)):
    return _private(user)
