from datetime import date as DateValue

from sqlalchemy import JSON, ForeignKey, LargeBinary, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class EventKind(Base):
    __tablename__ = "event_kinds"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60))
    color: Mapped[str] = mapped_column(String(7))
    reportable: Mapped[bool]
    archived: Mapped[bool] = mapped_column(default=False)
    birthday: Mapped[bool] = mapped_column(default=False)


class CalendarPolicy(Base):
    __tablename__ = "calendar_policy"
    id: Mapped[int] = mapped_column(primary_key=True)
    enabled: Mapped[bool]
    blocked: Mapped[list] = mapped_column(JSON)
    max_mb: Mapped[int]


class Attachment(Base):
    __tablename__ = "event_files"
    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    size: Mapped[int]
    content: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)


class Participation(Base):
    __tablename__ = "event_participation"
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    coming: Mapped[bool | None]
    reason: Mapped[str] = mapped_column(Text, default="")


class Reminder(Base):
    __tablename__ = "event_reminders"
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    day: Mapped[DateValue] = mapped_column(primary_key=True)
    seen: Mapped[bool] = mapped_column(default=False)
