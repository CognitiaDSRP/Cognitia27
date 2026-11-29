from functools import lru_cache
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.database import get_db
from app.models.user import User

bearer = HTTPBearer(auto_error=False)
_ASYMMETRIC_ALGS = {"ES256", "RS256", "EdDSA"}


@lru_cache(maxsize=4)
def _get_jwk_client(jwks_url: str) -> PyJWKClient:
    """Cache PyJWKClient instances per JWKS URL so keys are fetched and cached."""
    return PyJWKClient(jwks_url, cache_keys=True)


def _resolve_jwks_url() -> str | None:
    if settings.SUPABASE_JWKS_URL:
        return settings.SUPABASE_JWKS_URL
    if settings.SUPABASE_URL:
        return settings.SUPABASE_URL.rstrip("/") + "/auth/v1/.well-known/jwks.json"
    return None


def _verify_supabase_token(token: str) -> dict:
    """Verify a Supabase Auth JWT (ES256/RS256/EdDSA via JWKS, or HS256 via JWT secret)."""
    header = jwt.get_unverified_header(token)
    alg = header.get("alg")
    expected_issuer = settings.SUPABASE_URL.rstrip("/") + "/auth/v1" if settings.SUPABASE_URL else None
    decode_options = {"require": ["exp", "sub", "aud"]}

    if alg in _ASYMMETRIC_ALGS:
        jwks_url = _resolve_jwks_url()
        if not jwks_url:
            raise ValueError("SUPABASE_URL or SUPABASE_JWKS_URL is required for asymmetric JWT verification")
        signing_key = _get_jwk_client(jwks_url).get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=[alg],
            audience="authenticated",
            issuer=expected_issuer,
            options=decode_options,
        )
    elif alg == "HS256":
        if not settings.SUPABASE_JWT_SECRET:
            raise ValueError("SUPABASE_JWT_SECRET is required for HS256 JWT verification")
        claims = jwt.decode(
            token,
            settings.SUPABASE_JWT_SECRET,
            algorithms=["HS256"],
            audience="authenticated",
            issuer=expected_issuer,
            options=decode_options,
        )
    else:
        raise ValueError(f"Unsupported JWT algorithm: {alg}")

    if claims.get("role") != "authenticated":
        raise ValueError("Token is not an authenticated Supabase user token")
    return claims


def get_current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User:
    if not credentials:
        raise HTTPException(401, "Valid Supabase bearer token required")
    try:
        claims = _verify_supabase_token(credentials.credentials)
        user_id = UUID(claims["sub"])
        email = claims["email"]
        metadata = claims.get("user_metadata") or {}
        full_name = metadata.get("full_name", "")
        first_name = metadata.get("first_name") or (full_name.split(" ", 1)[0] if full_name else "")
        last_name = metadata.get("last_name") or (full_name.split(" ", 1)[1] if " " in full_name else "")
    except Exception as exc:
        raise HTTPException(401, "Invalid Supabase bearer token") from exc
    user = db.get(User, user_id)
    if user is None:
        user = User(user_id=user_id, first_name=first_name or "", last_name=last_name or "", email=email)
        db.add(user)
        try:
            db.commit()
        except Exception as exc:
            db.rollback()
            user = db.get(User, user_id)
            if user is None:
                raise HTTPException(409, "Could not initialize profile") from exc
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    allowed = {UUID(value.strip()) for value in settings.PAYMENT_VERIFIER_IDS.split(",") if value.strip()}
    if user.user_id not in allowed:
        raise HTTPException(403, "Administrator access required")
    return user
