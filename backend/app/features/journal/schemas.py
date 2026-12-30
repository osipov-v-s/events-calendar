from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Hours = Annotated[int, Field(ge=1, le=1000)]


class Topic(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    hours: Hours


class ProgramData(BaseModel):
    teacher_id: int
    name: Name
    hours: Hours
    topics: list[Topic] = Field(max_length=1000)
    version: int = 0


class Period(BaseModel):
    start: date
    end: date

    @model_validator(mode="after")
    def ordered(self):
        if not 2000 <= self.start.year <= self.end.year <= 2100 or not 0 <= (self.end - self.start).days <= 730:
            raise ValueError("Проверьте даты. Максимальная длина периода — два года.")
        return self


class ScheduleData(Period):
    group_id: int
    days: list[Annotated[int, Field(ge=0, le=6)]] = Field(min_length=1, max_length=7)
    count: int = Field(ge=1, le=10)
    topics: list[Topic] | None = Field(default=None, max_length=1000)
    version: int = 0


class GroupData(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
    students: list[Name] = Field(max_length=150)
    version: int = 0


class Holiday(Period):
    name: Name


class SchoolData(BaseModel):
    # Подтверждение относится только к показанному составу занятий и их версиям.
    approved: list[str] = Field(default_factory=list)
    holidays: list[Holiday] = Field(max_length=150)
    name: str = Field(max_length=250)
    city: str = Field(max_length=120)
    region: str = Field(max_length=120)
    year: str = Field(pattern=r"^([0-9]{4}/[0-9]{4})?$")
    facing: bool = True
    version: int


class Entry(BaseModel):
    key: str
    topic: str = Field(max_length=500)
    note: str = Field(max_length=500)
    marks: dict[str, Literal["+", "Н"]] = Field(max_length=150)


class Entries(BaseModel):
    version: int
    program_version: int
    group_version: int
    lessons: list[Entry] = Field(min_length=1, max_length=250)


class TopicPlan(BaseModel):
    version: int
    topics: list[Topic] = Field(max_length=1000)


class NewStudent(BaseModel):
    version: int
    name: Name
    joined: date


class Withdrawal(BaseModel):
    version: int
    withdrawn: date | None


class Comment(BaseModel):
    schedule_id: int | None = None
    text: Annotated[str, StringConstraints(min_length=1, max_length=600, strip_whitespace=True)]
