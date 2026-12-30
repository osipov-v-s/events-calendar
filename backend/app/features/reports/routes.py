from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy.orm import joinedload, selectinload

from app.database import Database
from app.features.auth.session import CurrentProfile, require_moderator_or_admin
from app.features.events.models import EventKind
from app.features.events.queries import calendar_now, within_period
from app.features.reports.pdf import render_report
from app.models import Event, User

router = APIRouter(prefix="/reports", tags=["reports"], dependencies=[Depends(require_moderator_or_admin)])


@router.get("/events.pdf", responses={200: {"content": {"application/pdf": {}}}})
def events_pdf(
    start: date,
    end: date,
    db: Database,
    request: Request,
    profile: CurrentProfile,
    user_id: Annotated[int | None, Query(gt=0)] = None,
):
    person = db.get(User, user_id) if user_id is not None else None
    if user_id is not None and person is None:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    query = (
        within_period(start, end, user_id)
        .where(~Event.kind.has(EventKind.reportable.is_(False)))
        .options(
            joinedload(Event.primary_lead),
            selectinload(Event.extra_leads),
            selectinload(Event.coorganizers),
            selectinload(Event.responses),
            joinedload(Event.kind),
        )
    )
    events = db.scalars(query).all()
    filename = f"events-{start}-{end}.pdf"
    return Response(
        render_report(events, start, end, person, now=calendar_now(request), reasons=profile.role == "MODERATOR"),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "no-store"},
    )
