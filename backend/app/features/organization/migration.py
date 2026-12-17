from sqlalchemy.engine import Connection

from app.database import add_missing_columns


def upgrade_organization(connection: Connection) -> None:
    add_missing_columns(connection, "organization_settings", {
        "block_past_deletion": "BOOLEAN NOT NULL DEFAULT FALSE",
        "block_past_creation": "BOOLEAN NOT NULL DEFAULT FALSE",
    })
