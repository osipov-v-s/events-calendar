from datetime import date as DateValue
from datetime import datetime, time
from uuid import uuid4

from sqlalchemy import (
    CheckConstraint,
    Column,
    Date,
    ForeignKey,
    String,
    Table,
    Text,
    Time,
    false,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

import app.features.events.models as event_models
from app.database import Base
from app.roles import UserRole

event_coorganizers = Table(
    "event_coorganizers",
    Base.metadata,
    Column("event_id", ForeignKey("events.id", ondelete="CASCADE"), primary_key=True),
    Column("user_id", ForeignKey("users.id"), primary_key=True, index=True),
)

notification_reads = Table(
    "notification_reads",
    Base.metadata,
    Column("user_id", ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("event_id", ForeignKey("events.id", ondelete="CASCADE"), primary_key=True, index=True),
)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('USER', 'MODERATOR')", name="user_role"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    last_name: Mapped[str] = mapped_column(String(80))
    first_name: Mapped[str] = mapped_column(String(80))
    middle_name: Mapped[str] = mapped_column(String(80), default="")
    birthday: Mapped[str | None] = mapped_column(String(5))
    phone: Mapped[str] = mapped_column(String(12), unique=True)
    role: Mapped[UserRole] = mapped_column(String(9), default="USER", server_default="USER")
    is_deleted: Mapped[bool] = mapped_column(default=False, server_default=false())
    password_hash: Mapped[str | None] = mapped_column(String(255))
    session_version: Mapped[str] = mapped_column(
        String(32),
        default=lambda: uuid4().hex,
        server_default="",
    )

    @property
    def full_name(self) -> str:
        return " ".join(part for part in (self.last_name, self.first_name, self.middle_name) if part)


event_leads = Table(
    "event_leads",
    Base.metadata,
    Column("event_id", ForeignKey("events.id", ondelete="CASCADE"), primary_key=True),
    Column("user_id", ForeignKey("users.id"), primary_key=True, index=True),
)


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (
        CheckConstraint("end_time > start_time", name="event_time_order"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(160))
    date: Mapped[DateValue] = mapped_column(Date, index=True)
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)
    location: Mapped[str] = mapped_column(String(240))
    responsible_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    is_held: Mapped[bool] = mapped_column(default=False, server_default=false())

    kind_id: Mapped[int | None] = mapped_column(ForeignKey("event_kinds.id"))
    kind: Mapped[event_models.EventKind | None] = relationship()
    no_lead: Mapped[bool] = mapped_column(default=False, server_default=false())
    birthday_for: Mapped[int | None]
    birthday_key: Mapped[str | None] = mapped_column(String(40))
    extra_leads: Mapped[list[User]] = relationship(secondary=event_leads, order_by=User.id)
    files: Mapped[list[event_models.Attachment]] = relationship(cascade="all, delete-orphan", passive_deletes=True)
    responses: Mapped[list[event_models.Participation]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True
    )
    primary_lead: Mapped[User] = relationship()

    coorganizers: Mapped[list[User]] = relationship(
        secondary=event_coorganizers,
        order_by=lambda: (User.last_name, User.first_name, User.middle_name, User.id),
    )

    @property
    def responsible(self) -> User | None:
        return None if self.no_lead else self.primary_lead

    def has_started(self, local_now: datetime) -> bool:
        return (self.date, self.start_time) <= (local_now.date(), local_now.time())

    @property
    def participant_ids(self) -> set[int]:
        return (set() if self.no_lead else {self.responsible_id}) | {
            p.id for p in self.extra_leads + self.coorganizers
        }

    def attendance_ids(self, local_now: datetime) -> set[int] | None:
        # До начала известны только намерения. После начала даже нулевая явка значима.
        if not self.has_started(local_now):
            return None
        return {r.user_id for r in self.responses if r.coming} & self.participant_ids

    @property
    def leads(self):
        return ([self.responsible] if self.responsible else []) + self.extra_leads
