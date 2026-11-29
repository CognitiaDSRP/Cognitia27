from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    DATABASE_URL: str
    SUPABASE_JWT_SECRET: str | None = None
    SUPABASE_URL: str | None = None
    SUPABASE_JWKS_URL: str | None = None
    PAYMENT_FORM_URL: str | None = None
    PAYMENT_VERIFIER_IDS: str = ""
    PAYMENT_FORM_SECRET: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra = "ignore"
        )

settings = Settings()
