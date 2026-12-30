from datetime import date, datetime
from typing import ClassVar

from sqlalchemy import JSON, ForeignKey, String, Text, false
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models import User


class Program(Base):
    __tablename__ = "journal_programs"
    id: Mapped[int] = mapped_column(primary_key=True)
    deleted: Mapped[bool] = mapped_column(default=False, server_default=false())
    teacher_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(180))
    hours: Mapped[int]
    topics: Mapped[list] = mapped_column(JSON)
    version: Mapped[int] = mapped_column()
    teacher: Mapped[User] = relationship()
    reviews: Mapped[list["Review"]] = relationship()
    schedules: Mapped[list["Schedule"]] = relationship(order_by="Schedule.id", back_populates="program")
    __mapper_args__: ClassVar[dict] = {"version_id_col": version}


class Group(Base):
    __tablename__ = "journal_groups"
    id: Mapped[int] = mapped_column(primary_key=True)
    # Школьный шаблон не имеет владельца. Личные списки доступны создавшему их педагогу.
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(String(60))
    students: Mapped[list] = mapped_column(JSON)
    version: Mapped[int] = mapped_column()
    __mapper_args__: ClassVar[dict] = {"version_id_col": version}


class Schedule(Base):
    __tablename__ = "journal_schedules"
    id: Mapped[int] = mapped_column(primary_key=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("journal_programs.id"), index=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("journal_groups.id"), index=True)
    start: Mapped[date]
    end: Mapped[date]
    days: Mapped[list] = mapped_column(JSON)
    count: Mapped[int]
    topics: Mapped[list | None] = mapped_column(JSON, nullable=True)
    # Дата и номер урока сохраняют связь с отметками при правках расписания.
    records: Mapped[dict] = mapped_column(JSON, default=dict)
    version: Mapped[int] = mapped_column()
    program: Mapped[Program] = relationship(back_populates="schedules")
    group: Mapped[Group] = relationship()
    __mapper_args__: ClassVar[dict] = {"version_id_col": version}


class Review(Base):
    __tablename__ = "journal_reviews"
    id: Mapped[int] = mapped_column(primary_key=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("journal_programs.id"), index=True)
    schedule_id: Mapped[int | None] = mapped_column(ForeignKey("journal_schedules.id"))
    author_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    author: Mapped[str] = mapped_column(String(250))
    created: Mapped[datetime]
    text: Mapped[str] = mapped_column(Text)
    read: Mapped[bool] = mapped_column(default=False)


class School(Base):
    __tablename__ = "journal_school"
    id: Mapped[int] = mapped_column(primary_key=True)
    holidays: Mapped[list] = mapped_column(JSON, default=list)
    cover: Mapped[dict] = mapped_column(JSON, default=dict)
    source: Mapped[str | None] = mapped_column(String(64))
    version: Mapped[int] = mapped_column()
    __mapper_args__: ClassVar[dict] = {"version_id_col": version}


class CancelledLesson(Base):
    """Снимок заполненного занятия, снятого администратором при изменении календаря."""

    __tablename__ = "journal_cancelled_lessons"
    id: Mapped[int] = mapped_column(primary_key=True)
    schedule_id: Mapped[int] = mapped_column(ForeignKey("journal_schedules.id"), index=True)
    key: Mapped[str] = mapped_column(String(16))
    record: Mapped[dict] = mapped_column(JSON)
    cancelled_at: Mapped[datetime]
