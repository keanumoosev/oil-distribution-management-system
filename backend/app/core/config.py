from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    PROJECT_NAME: str = "Engine Oil Logistics API"
    # PostgreSQL connection string matches docker-compose.yml
    SQLALCHEMY_DATABASE_URI: str = "postgresql+psycopg://oil_admin:secretpassword@localhost:5432/oil_logistics"
    
    # Secret key for JWT authentication
    SECRET_KEY: str = "super-secret-development-key"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 8  # 8 days

    model_config = SettingsConfigDict(case_sensitive=True)

settings = Settings()