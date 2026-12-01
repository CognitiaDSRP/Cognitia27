from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    DATABASE_URL: str
    SUPABASE_URL: str | None = None
    SUPABASE_ANON_KEY: str | None = None
    PAYMENT_FORM_URL: str | None = None
    GOOGLE_CLIENT_ID: str | None = None
    JWT_SECRET: str | None = None
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 10080
    SERVICE_API_KEY: str | None = None
    CORS_ORIGINS: str = ""
    GOOGLE_SERVICE_ACCOUNT_FILE: str = "secrets/service_account.json"
    GOOGLE_OAUTH_CLIENT_FILE: str = "secrets/client_secret.json"
    GOOGLE_OAUTH_TOKEN_FILE: str = "secrets/google_oauth_token.json"
    GOOGLE_SPREADSHEET_ID: str = "1aqLHtjwt1g0ogBAmrj4ja-dQyKhcgqAXPjaeFb64WI8"
    GOOGLE_DRIVE_ROOT_ID: str = "1grfYjKpdYqh2htvDF5aL1rg-kex20Nxl"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra = "ignore"
        )

settings = Settings()
