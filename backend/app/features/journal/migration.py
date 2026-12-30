from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import add_missing_columns

from .models import Group, Schedule


def assign_personal_groups(db):
    # Сохраняем ID учеников, по которым уже записана посещаемость.
    copies = {}
    for item in db.scalars(select(Schedule).join(Schedule.group).where(Group.owner_id.is_(None))):
        owner = item.program.teacher_id
        key = (owner, item.group_id)
        if key not in copies:
            copies[key] = Group(owner_id=owner, name=item.group.name, students=item.group.students)
        item.group = copies[key]
    db.flush()


def upgrade_journal(connection):
    add_missing_columns(connection, "journal_programs", {"deleted": "BOOLEAN NOT NULL DEFAULT FALSE"})
    add_missing_columns(connection, "journal_reviews", {"schedule_id": "INTEGER REFERENCES journal_schedules(id)"})
    with Session(bind=connection) as db:
        assign_personal_groups(db)
        db.commit()
