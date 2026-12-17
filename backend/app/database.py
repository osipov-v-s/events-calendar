import logging
from collections.abc import Iterator
from socket import create_connection
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import URL, create_engine, event, inspect
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.orm import DeclarativeBase, Session

from app.config import Settings

logger = logging.getLogger("uvicorn.error")


class Base(DeclarativeBase):
    pass


def add_missing_columns(connection: Connection, table: str, definitions: dict[str, str]) -> None:
    # Имена и определения столбцов задаются только в миграциях приложения.
    existing = {column["name"] for column in inspect(connection).get_columns(table)}
    if_not_exists = " IF NOT EXISTS" if connection.dialect.name == "postgresql" else ""
    for name, definition in definitions.items():
        if name not in existing:
            connection.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN{if_not_exists} {name} {definition}")


def create_database_engine(settings: Settings) -> Engine:
    backend = settings.database_backend
    if backend == "auto":
        try:
            with create_connection((settings.postgres_host, settings.postgres_port), timeout=3):
                backend = "postgres"
        except ConnectionRefusedError:
            # Проверяем только доступность порта. Ошибки входа и SQL должны прервать запуск.
            logger.warning("PostgreSQL отклонил TCP-подключение. До перезапуска используем SQLite: %s", settings.sqlite_file)
            backend = "sqlite"

    if backend == "postgres":
        return create_engine(settings.postgres_url, pool_pre_ping=True, connect_args={"connect_timeout": 5})

    path = settings.sqlite_file
    path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(URL.create("sqlite", database=str(path)), connect_args={"timeout": 10})

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record):
        # SQLite применяет внешние ключи, включая каскадное удаление, по настройке каждого подключения.
        cursor = connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys=ON")
        finally:
            cursor.close()

    return engine


def get_db(request: Request) -> Iterator[Session]:
    with request.app.state.sessions() as session:
        yield session


Database = Annotated[Session, Depends(get_db)]
