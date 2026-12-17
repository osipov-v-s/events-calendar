from sqlalchemy import CheckConstraint, LargeBinary, String, false
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class OrganizationSettings(Base):
    __tablename__ = "organization_settings"
    __table_args__ = (CheckConstraint("id = 1", name="organization_singleton"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    logo: Mapped[bytes | None] = mapped_column(LargeBinary)
    logo_version: Mapped[str | None] = mapped_column(String(64))
    block_past_deletion: Mapped[bool] = mapped_column(server_default=false())
    block_past_creation: Mapped[bool] = mapped_column(server_default=false())
