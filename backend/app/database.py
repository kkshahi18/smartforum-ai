from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    database_url: str
    jwt_secret_key: str
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    frontend_origin: str = "http://localhost:5173"
    access_token_minutes: int = Field(default=480, ge=1, le=1440)
    ai_requests_per_minute: int = Field(default=5, ge=1)
    ai_requests_per_day: int = Field(default=50, ge=1)
    ai_characters_per_day: int = Field(default=50000, ge=1)
    ai_timeout_ms: int = Field(default=20000, ge=1000, le=25000)
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    with SessionLocal() as db:
        yield db
