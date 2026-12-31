
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "NexText API"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"
    DATABASE_URL: str
    OTP_SECRET_KEY: str
    TEST_DATABASE_URL: str

    FRONTEND_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    SUPABASE_URL: str | None = None
    SUPABASE_SECRET_KEY: str | None = None
    SUPABASE_STORAGE_BUCKET: str = "nextext-media"
    MAX_ATTACHMENT_SIZE_BYTES: int = 50 * 1024 * 1024

    METERED_DOMAIN: str | None = None
    METERED_TURN_API_KEY: str | None = None

    LIVEKIT_URL: str | None = None
    LIVEKIT_API_KEY: str | None = None
    LIVEKIT_API_SECRET: str | None = None
    
    OTP_TESTING_MODE: bool = False
    OTP_TEST_PHONE_NUMBERS: list[str] = []

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
