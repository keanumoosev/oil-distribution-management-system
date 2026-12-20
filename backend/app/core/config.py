import re

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "Engine Oil Logistics API"

    # Docker Compose and local runs both set DATABASE_URL.
    DATABASE_URL: str = "postgresql://admin:adminpassword@localhost:5432/engine_oil_logistics"

    # Secret key for JWT authentication (override in .env for any real deployment)
    SECRET_KEY: str = "super-secret-development-key"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 8  # 8 days

    # Comma-separated list of allowed browser origins, or "*" for development.
    CORS_ORIGINS: str = "*"

    model_config = SettingsConfigDict(case_sensitive=True)

    @property
    def SQLALCHEMY_DATABASE_URI(self) -> str:
        """DATABASE_URL normalised to the installed driver (psycopg2)."""
        return re.sub(r"^postgres(ql)?(\+\w+)?://", "postgresql+psycopg2://", self.DATABASE_URL)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


settings = Settings()
