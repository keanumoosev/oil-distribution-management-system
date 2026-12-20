import re

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Publicly known values (code default, .env.example placeholder): anyone could forge tokens with them.
INSECURE_SECRET_KEYS = {"super-secret-development-key", "change-me-long-random-string", ""}
MIN_SECRET_KEY_LENGTH = 32


class Settings(BaseSettings):
    PROJECT_NAME: str = "Engine Oil Logistics API"

    # Docker Compose and local runs both set DATABASE_URL.
    DATABASE_URL: str = "postgresql://admin:adminpassword@localhost:5432/engine_oil_logistics"

    # Secret key for JWT authentication. Must be set in .env; the default is refused at startup.
    SECRET_KEY: str = "super-secret-development-key"
    # Set to true only on a throwaway dev machine to start with a weak or default SECRET_KEY.
    ALLOW_INSECURE_DEV_SECRET: bool = False
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 8  # 8 days

    # Comma-separated list of allowed browser origins, or "*" for development.
    CORS_ORIGINS: str = "*"

    model_config = SettingsConfigDict(case_sensitive=True)

    @model_validator(mode="after")
    def _refuse_insecure_secret_key(self) -> "Settings":
        weak = self.SECRET_KEY in INSECURE_SECRET_KEYS or len(self.SECRET_KEY) < MIN_SECRET_KEY_LENGTH
        if weak and not self.ALLOW_INSECURE_DEV_SECRET:
            raise ValueError(
                f"SECRET_KEY is a known default or shorter than {MIN_SECRET_KEY_LENGTH} characters. "
                'Generate one with: python3 -c "import secrets; print(secrets.token_urlsafe(48))" '
                "and put it in .env (or set ALLOW_INSECURE_DEV_SECRET=true for local development only)."
            )
        return self

    @property
    def SQLALCHEMY_DATABASE_URI(self) -> str:
        """DATABASE_URL normalised to the installed driver (psycopg2)."""
        return re.sub(r"^postgres(ql)?(\+\w+)?://", "postgresql+psycopg2://", self.DATABASE_URL)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


settings = Settings()
