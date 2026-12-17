from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.features.organization.models import OrganizationSettings

SETTINGS_ID = 1


class EventRestrictions(BaseModel):
    block_past_deletion: bool = False
    block_past_creation: bool = False


class OrganizationView(EventRestrictions):
    name: str = "Календарь мероприятий"
    logo_version: str | None = None


def get_organization(db: Session) -> OrganizationView:
    row = db.execute(
        select(
            OrganizationSettings.name,
            OrganizationSettings.logo_version,
            OrganizationSettings.block_past_deletion,
            OrganizationSettings.block_past_creation,
        ).where(OrganizationSettings.id == SETTINGS_ID),
    ).mappings().one_or_none()
    return OrganizationView(**row) if row is not None else OrganizationView()
