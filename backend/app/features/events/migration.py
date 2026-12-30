from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.database import add_missing_columns


def upgrade_events(connection: Connection) -> None:
    add_missing_columns(connection, "push_deliveries", {"daily": "BOOLEAN NOT NULL DEFAULT FALSE"})
    add_missing_columns(
        connection,
        "events",
        {
            "is_held": "BOOLEAN NOT NULL DEFAULT FALSE",
            "kind_id": "INTEGER REFERENCES event_kinds(id)",
            "no_lead": "BOOLEAN NOT NULL DEFAULT FALSE",
            "birthday_for": "INTEGER",
            "birthday_key": "VARCHAR(40)",
        },
    )
    connection.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS birthday_unique ON events (birthday_key)"))
    connection.execute(
        text(
            "INSERT INTO calendar_policy(id,enabled,blocked,max_mb) VALUES "
            """(1,FALSE,'["exe","cmd","bat","js","msi","ps1","vbs","sh"]',10) ON CONFLICT DO NOTHING"""
        )
    )

    # Генерация ID остаётся за БД. Архивированный тип не создаём повторно.
    connection.execute(
        text("""
        INSERT INTO event_kinds(name, color, reportable, archived, birthday)
        SELECT 'День рождения', '#D94682', FALSE, FALSE, TRUE
        WHERE NOT EXISTS (SELECT 1 FROM event_kinds WHERE birthday)
    """)
    )
