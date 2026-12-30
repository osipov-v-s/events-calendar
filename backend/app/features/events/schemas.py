from datetime import date as DateValue
from datetime import time
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PositiveInt,
    StrictBool,
    StringConstraints,
    model_validator,
)

from app.features.users.schemas import Person


class FileInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    size: int


class Upload(BaseModel):
    name: str = Field(max_length=200)
    data: str


class KindView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    color: str


class EventSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    date: DateValue
    start_time: time
    end_time: time
    location: str
    responsible: Person | None
    is_held: bool
    extra_leads: list[Person]
    kind: KindView | None
    birthday_for: int | None
    coming: bool | None = None


class EventDetails(EventSummary):
    files: list[FileInfo]
    coorganizers: list[Person]
    description: str


class EventCreate(BaseModel):
    extra_lead_ids: list[PositiveInt] = Field(default_factory=list, max_length=3000)
    kind_id: int | None = None
    uploads: list[Upload] = Field(default_factory=list, max_length=15)
    keep_files: list[PositiveInt] | None = None
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
    date: DateValue
    start_time: time
    end_time: time
    location: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]
    responsible_id: PositiveInt
    coorganizer_ids: list[PositiveInt] = Field(default_factory=list, max_length=3000)
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=4000)] = ""

    @model_validator(mode="after")
    def validate_event(self):
        for value in (self.start_time, self.end_time):
            if value.tzinfo is not None or value.second or value.microsecond:
                raise ValueError("Укажите местное время с точностью до минут")
        if self.start_time >= self.end_time:
            raise ValueError("Время окончания должно быть позже времени начала")
        leads = set(self.extra_lead_ids)
        if (
            len(leads) != len(self.extra_lead_ids)
            or self.responsible_id in leads
            or leads.intersection(self.coorganizer_ids)
        ):
            raise ValueError("У каждого участника должна быть одна роль.")
        if self.responsible_id in self.coorganizer_ids:
            raise ValueError("Ответственный уже участвует в мероприятии")
        if len(self.coorganizer_ids) != len(set(self.coorganizer_ids)):
            raise ValueError("Выберите каждого соорганизатора один раз")
        return self


class EventUpdate(EventCreate):
    # При архивном ответственном можно сохранить прежнее назначение.
    responsible_id: PositiveInt | None


class EventCompletion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    is_held: StrictBool
