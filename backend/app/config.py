from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

BACKEND_DIR = Path(__file__).resolve().parents[1]
LOCAL_ENV = BACKEND_DIR / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(BACKEND_DIR.parent / ".env", LOCAL_ENV), env_file_encoding="utf-8",
        extra="ignore", hide_input_in_errors=True,
    )

    database_backend: Literal["postgres", "sqlite", "auto"] = "postgres"
    sqlite_path: Path = Path("data/calendar.sqlite3")
    postgres_host: str = "127.0.0.1"
    postgres_port: int = 5432
    postgres_user: str = "calendar"
    postgres_db: str = "calendar"
    postgres_password: SecretStr | None = None
    jwt_secret: SecretStr = Field(min_length=32)
    admin_login: str = Field(default="admin", min_length=1, max_length=100)
    admin_password: SecretStr = Field(min_length=12, max_length=256)
    calendar_timezone: str = "Asia/Krasnoyarsk"
    cors_origins: str = "https://localhost,capacitor://localhost"
    firebase_credentials_file: str = ""

    @field_validator("calendar_timezone")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as exc:
            raise ValueError("Use an IANA time zone, for example Asia/Krasnoyarsk") from exc
        return value

    @property
    def sqlite_file(self) -> Path:
        return (BACKEND_DIR / self.sqlite_path).resolve()

    @property
    def postgres_url(self) -> URL:
        password = self.postgres_password.get_secret_value() if self.postgres_password else ""
        if not password:
            raise ValueError("Для подключения к PostgreSQL задайте POSTGRES_PASSWORD в .env")
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=password,
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )
