import secrets
from uuid import UUID
from fastapi import Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.security import decode_access_token
from app.db.database import get_db
from app.models.user import User

bearer = HTTPBearer(auto_error=False)


def get_current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User:
    if not credentials:
        raise HTTPException(401, "Bearer token required", headers={"WWW-Authenticate": "Bearer"})
    try:
        claims = decode_access_token(credentials.credentials)
        user_id = UUID(claims["sub"])
    except Exception as exc:
        raise HTTPException(401, "Invalid or expired bearer token", headers={"WWW-Authenticate": "Bearer"}) from exc
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(401, "User not found", headers={"WWW-Authenticate": "Bearer"})
    if user.account_status != "active":
        raise HTTPException(403, "Account is inactive")
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Forbidden: Admin privileges required")
    return user


def verify_service_api_key(x_api_key: str | None = Header(default=None, alias="X-API-Key")) -> None:
    if not settings.SERVICE_API_KEY:
        raise HTTPException(500, "SERVICE_API_KEY is not configured")
    if not x_api_key or not secrets.compare_digest(settings.SERVICE_API_KEY, x_api_key):
        raise HTTPException(403, "Invalid service API key")
