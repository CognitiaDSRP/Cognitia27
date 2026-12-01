"""One-time desktop OAuth setup; writes an ignored refresh-token file."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from google_auth_oauthlib.flow import InstalledAppFlow
from app.core.config import settings
from app.services.google_oauth import SCOPES
from app.services.google_oauth import _backend_path


def main() -> None:
    client_file = _backend_path(settings.GOOGLE_OAUTH_CLIENT_FILE)
    token_file = _backend_path(settings.GOOGLE_OAUTH_TOKEN_FILE)
    if not client_file.is_file():
        raise FileNotFoundError(f"Download your Desktop OAuth client JSON to {client_file}")
    flow = InstalledAppFlow.from_client_secrets_file(str(client_file), SCOPES)
    credentials = flow.run_local_server(
        port=0, access_type="offline", prompt="consent", open_browser=False,
        authorization_prompt_message="Open this Google authorization URL in your browser:\n{url}",
    )
    temporary = token_file.with_suffix(token_file.suffix + ".tmp")
    temporary.write_text(credentials.to_json(), encoding="utf-8")
    temporary.replace(token_file)
    print(f"OAuth refresh token saved to {token_file}")


if __name__ == "__main__":
    main()
