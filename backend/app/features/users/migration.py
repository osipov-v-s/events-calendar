from sqlalchemy.engine import Connection

from app.database import add_missing_columns


def upgrade_users(connection: Connection) -> None:
    """Обновляет существующую таблицу пользователей SQLite и PostgreSQL."""
    add_missing_columns(
        connection,
        "users",
        {
            "birthday": "VARCHAR(5)",
            "role": "VARCHAR(9) NOT NULL DEFAULT 'USER' CONSTRAINT user_role CHECK (role IN ('USER', 'MODERATOR'))",
            "password_hash": "VARCHAR(255)",
            "session_version": "VARCHAR(32) NOT NULL DEFAULT ''",
            "is_deleted": "BOOLEAN NOT NULL DEFAULT FALSE",
        },
    )
