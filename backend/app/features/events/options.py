import re
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select

from app.database import Database
from app.features.auth.session import CurrentProfile, require_admin
from app.models import Event

from .models import CalendarPolicy, EventKind
from .queries import calendar_now

router = APIRouter(prefix="/calendar", tags=["calendar"])
admin = [Depends(require_admin)]


class Options(BaseModel):
    enabled: bool
    max_mb: int = Field(ge=1, le=50)
    blocked: list[str] = Field(max_length=200)

    @field_validator("blocked")
    @classmethod
    def extensions(cls, values):
        result = sorted({v.strip().lower().lstrip(".") for v in values})
        if any(not re.fullmatch(r"[\w-]{1,24}", v) for v in result):
            raise ValueError("Укажите расширения без пробелов и специальных символов.")
        return result


class Kind(BaseModel):
    name: str = Field(min_length=1, max_length=60, pattern=r".*\S.*")
    color: str = Field(pattern=r"^#[a-fA-F0-9]{6}$")
    reportable: bool


@router.get("/options")
def options(db: Database, profile: CurrentProfile):
    policy = db.get(CalendarPolicy, 1)
    kinds = db.scalars(select(EventKind).where(EventKind.archived.is_(False)).order_by(EventKind.id))
    return {"enabled": policy.enabled, "blocked": policy.blocked, "max_mb": policy.max_mb, "kinds": list(kinds)}


@router.put("/options", dependencies=admin)
def configure(data: Options, db: Database):
    policy = db.get(CalendarPolicy, 1)
    for key, value in data.model_dump().items():
        setattr(policy, key, value)
    db.commit()
    return data


def active_kind(db, kind_id):
    kind = db.get(EventKind, kind_id, with_for_update=True)
    if not kind or kind.archived:
        raise HTTPException(404, "Тип не найден")
    return kind


@router.post("/types", dependencies=admin)
def set_kind(data: Kind, db: Database, kind_id: int | None = None):
    kind = active_kind(db, kind_id) if kind_id else EventKind()
    for key, value in data.model_dump().items():
        setattr(kind, key, value)
    db.add(kind)
    db.commit()
    return kind


@router.delete("/types/{kind_id}", dependencies=admin)
def remove_kind(kind_id: int, request: Request, db: Database):
    kind = active_kind(db, kind_id)
    since = calendar_now(request).date() - timedelta(days=90)
    if db.scalar(select(Event.id).where(Event.kind_id == kind_id, Event.date >= since).limit(1)):
        raise HTTPException(409, "Тип используется за последние 90 дней или в предстоящих событиях.")
    kind.archived = True
    db.commit()
    return Response(status_code=204)
