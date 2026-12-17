from sqlalchemy.engine import Connection

from app.database import add_missing_columns


def upgrade_events(connection: Connection) -> None:
    add_missing_columns(connection, "events", {"is_held": "BOOLEAN NOT NULL DEFAULT FALSE"})
