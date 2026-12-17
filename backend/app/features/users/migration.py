from sqlalchemy import inspect
from sqlalchemy.engine import Connection


def upgrade_users(connection: Connection) -> None:
    """Обновляет существующую таблицу пользователей SQLite и PostgreSQL."""
    existing = {column["name"] for column in inspect(connection).get_columns("users")}
    definitions = {
        "role": "VARCHAR(9) NOT NULL DEFAULT 'USER' CONSTRAINT user_role CHECK (role IN ('USER', 'MODERATOR'))",
        "password_hash": "VARCHAR(255)",
        "session_version": "VARCHAR(32) NOT NULL DEFAULT ''",
        "is_deleted": "BOOLEAN NOT NULL DEFAULT FALSE",
    }
    if_not_exists = " IF NOT EXISTS" if connection.dialect.name == "postgresql" else ""
    for name, definition in definitions.items():
        if name not in existing:
            connection.exec_driver_sql(f"ALTER TABLE users ADD COLUMN{if_not_exists} {name} {definition}")
