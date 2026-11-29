"""Load and refresh the user's local Google OAuth credentials."""
from pathlib import Path
import os

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials

from app.core.config import settings

SCOPES = ["https://www.googleapis.com/auth/drive", "https://www.googleapis.com/auth/spreadsheets"]


def _backend_path(value: str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else Path(__file__).resolve().parents[2] / path


def load_google_credentials() -> Credentials:
    token_path = _backend_path(settings.GOOGLE_OAUTH_TOKEN_FILE)
    if not token_path.is_file():
        raise FileNotFoundError(f"Google OAuth token not found at {token_path}; run scripts/authorize_google_drive.py")
    credentials = Credentials.from_authorized_user_file(str(token_path), scopes=SCOPES)
    if not credentials.valid:
        if not credentials.expired or not credentials.refresh_token:
            raise RuntimeError("Google OAuth credentials are invalid; rerun scripts/authorize_google_drive.py")
        credentials.refresh(Request())
        temporary = token_path.with_suffix(token_path.suffix + ".tmp")
        temporary.write_text(credentials.to_json(), encoding="utf-8")
        os.replace(temporary, token_path)
    return credentials
