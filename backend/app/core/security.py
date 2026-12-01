from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
import json
import jwt
from fastapi import HTTPException
from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2 import id_token
from app.core.config import settings


def verify_google_token(token: str) -> dict:
    if not settings.GOOGLE_CLIENT_ID:
        raise HTTPException(500, "GOOGLE_CLIENT_ID is not configured")
    try:
        claims = id_token.verify_oauth2_token(token, GoogleRequest(), settings.GOOGLE_CLIENT_ID)
    except Exception as exc:
        raise HTTPException(401, "Invalid Google ID token") from exc
    if not claims.get("sub") or not claims.get("email") or not claims.get("email_verified", False):
        raise HTTPException(400, "Google token is missing a verified account identity")
    return claims


def exchange_google_token_for_supabase_user(token: str) -> dict:
    if not settings.SUPABASE_URL or not settings.SUPABASE_ANON_KEY:
        raise HTTPException(500, "Supabase URL and anon key are required for Google sign-in")
    endpoint = settings.SUPABASE_URL.rstrip("/") + "/auth/v1/token?grant_type=id_token"
    body = json.dumps({"provider": "google", "id_token": token}).encode()
    request = Request(endpoint, data=body, headers={"apikey": settings.SUPABASE_ANON_KEY, "Content-Type": "application/json"}, method="POST")
    try:
        with urlopen(request, timeout=12) as response:
            payload = json.loads(response.read())
    except HTTPError as exc:
        # Supabase Auth returns a safe, user-facing error code/message here (for
        # example, an invalid API key or a Google provider that is disabled).
        # Preserve that detail so the dashboard can distinguish configuration
        # problems from an expired Catalyst session; never include request data.
        try:
            error_payload = json.loads(exc.read())
        except (json.JSONDecodeError, UnicodeDecodeError):
            error_payload = {}
        detail = (error_payload.get("msg") or error_payload.get("message") or
                  error_payload.get("error_description") or error_payload.get("error"))
        if isinstance(detail, dict):
            detail = detail.get("message") or detail.get("code")
        safe_detail = " ".join(str(detail).split())[:240] if detail else "request rejected"
        raise HTTPException(401, f"Supabase Google sign-in failed ({exc.code}): {safe_detail}") from exc
    except (URLError, TimeoutError) as exc:
        raise HTTPException(503, "Could not connect to Supabase Auth") from exc
    auth_user = payload.get("user") or {}
    if not auth_user.get("id"):
        raise HTTPException(401, "Supabase response did not include an authenticated user")
    return auth_user


def create_access_token(user_id: str, email: str, role: str) -> str:
    if not settings.JWT_SECRET or settings.JWT_ALGORITHM != "HS256":
        raise HTTPException(500, "JWT_SECRET and HS256 JWT_ALGORITHM are required")
    now = datetime.now(timezone.utc)
    payload = {"sub": user_id, "email": email, "role": role,
               "iat": now, "exp": now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
               "iss": "catalyst-api"}
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    if not settings.JWT_SECRET or settings.JWT_ALGORITHM != "HS256":
        raise ValueError("Catalyst JWT must be configured with HS256")
    return jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"], issuer="catalyst-api", options={"require": ["exp", "sub", "iss"]})
