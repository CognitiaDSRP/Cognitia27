# Local backend credentials

Place local Google credential JSON files in this directory. These files are
ignored by Git. Never commit or share the credential contents.

Expected default paths:

- `service_account.json`
- `client_secret.json` (or `client_secret_local.json` for a local OAuth client)
- `google_oauth_token.json` (created by `scripts/authorize_google_drive.py`)

Override the service-account, OAuth-client, and OAuth-token paths with
`GOOGLE_SERVICE_ACCOUNT_FILE`, `GOOGLE_OAUTH_CLIENT_FILE`, and
`GOOGLE_OAUTH_TOKEN_FILE` in the backend environment when needed.

After placing a Desktop OAuth client file at `secrets/client_secret.json`, run
`python scripts/authorize_google_drive.py` from the backend directory to create
the token file.
