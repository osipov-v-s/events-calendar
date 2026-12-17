from hashlib import sha256
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import StringConstraints
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from app.database import Database
from app.features.auth.session import require_admin
from app.features.organization.logo import MAX_LOGO_BASE64_LENGTH, normalize_logo
from app.features.organization.models import OrganizationSettings
from app.features.organization.settings import SETTINGS_ID, EventRestrictions, OrganizationView, get_organization

router = APIRouter(prefix="/organization", tags=["organization"])


class OrganizationUpdate(EventRestrictions):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    logo: Annotated[str, StringConstraints(min_length=1, max_length=MAX_LOGO_BASE64_LENGTH)] | None = None


@router.put("", response_model=OrganizationView, dependencies=[Depends(require_admin)])
def save_organization(data: OrganizationUpdate, db: Database) -> OrganizationView:
    # Старые версии приложения присылают только название и логотип.
    values = data.model_dump(exclude_unset=True, exclude={"logo"})
    # Пропущенное поле сохраняет логотип, явное null убирает его.
    if "logo" in data.model_fields_set:
        try:
            logo = normalize_logo(data.logo) if data.logo is not None else None
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        values.update(logo=logo, logo_version=sha256(logo).hexdigest() if logo is not None else None)

    insert = sqlite_insert if db.get_bind().dialect.name == "sqlite" else postgres_insert
    db.execute(
        insert(OrganizationSettings).values(id=SETTINGS_ID, **values).on_conflict_do_update(
            index_elements=[OrganizationSettings.id], set_=values,
        ),
    )
    organization = get_organization(db)
    db.commit()
    return organization


@router.get("/logo")
def get_logo(db: Database) -> Response:
    logo = db.scalar(select(OrganizationSettings.logo).where(OrganizationSettings.id == SETTINGS_ID))
    if logo is None:
        raise HTTPException(status_code=404, detail="Логотип не установлен")
    return Response(
        logo, media_type="image/png",
        headers={"Cache-Control": "no-cache", "X-Content-Type-Options": "nosniff"},
    )
