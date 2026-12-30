from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, StrictBool
from sqlalchemy import select

from app.database import Database
from app.features.auth.session import CurrentProfile, CurrentUserId
from app.models import Event

from .models import Participation

router = APIRouter(prefix="/events", tags=["events"])


class Reply(BaseModel):
    coming: StrictBool
    reason: str = Field(default="", max_length=500)


def participant(db, event_id, user_id):
    event = db.get(Event, event_id, with_for_update=True)
    if not event or user_id not in event.participant_ids:
        raise HTTPException(403, "Пользователь не назначен на это мероприятие.")
    row = db.get(Participation, (event_id, user_id))
    if row is None:
        row = Participation(event_id=event_id, user_id=user_id)
        db.add(row)
    return row


@router.get("/{event_id}/responses")
def responses(event_id: int, db: Database, profile: CurrentProfile):
    query = select(Participation).where(Participation.event_id == event_id)
    if profile.role == "USER":
        query = query.where(Participation.user_id == profile.id)
    return [
        {
            "user_id": r.user_id,
            "coming": r.coming,
            "reason": r.reason if profile.role == "MODERATOR" or r.user_id == profile.id else "",
        }
        for r in db.scalars(query)
    ]


@router.put("/{event_id}/reply")
def reply(event_id: int, data: Reply, user_id: CurrentUserId, db: Database):
    if not data.coming and not data.reason.strip():
        raise HTTPException(422, "Укажите причину отказа.")
    row = participant(db, event_id, user_id)
    row.coming = data.coming
    row.reason = "" if data.coming else data.reason.strip()
    db.commit()
    return data
