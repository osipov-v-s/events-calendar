from datetime import date as DateValue
from datetime import datetime, time
from uuid import uuid4

from sqlalchemy import CheckConstraint, Column, Date, ForeignKey, String, Table, Text, Time, false
from sqlalchemy.orm import Mapped, mapped_column, relationship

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
    phone: Mapped[str] = mapped_column(String(12), unique=True)
    role: Mapped[UserRole] = mapped_column(String(9), default="USER", server_default="USER")
    is_deleted: Mapped[bool] = mapped_column(default=False, server_default=false())
    password_hash: Mapped[str | None] = mapped_column(String(255))
    session_version: Mapped[str] = mapped_column(
        String(32), default=lambda: uuid4().hex, server_default="",
    )

    @property
    def full_name(self) -> str:
        return " ".join(part for part in (self.last_name, self.first_name, self.middle_name) if part)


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

    responsible: Mapped[User] = relationship()
    coorganizers: Mapped[list[User]] = relationship(
        secondary=event_coorganizers,
        order_by=lambda: (User.last_name, User.first_name, User.middle_name, User.id),
    )

    def has_started(self, local_now: datetime) -> bool:
        return (self.date, self.start_time) <= (local_now.date(), local_now.time())

    @property
    def participant_ids(self) -> set[int]:
        return {self.responsible_id} | {person.id for person in self.coorganizers}
