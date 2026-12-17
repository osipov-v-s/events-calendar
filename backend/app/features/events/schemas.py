from datetime import date as DateValue
from datetime import time
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, PositiveInt, StrictBool, StringConstraints, model_validator

from app.features.users.schemas import Person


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


class EventDetails(EventSummary):
    coorganizers: list[Person]
    description: str


class EventCreate(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
    date: DateValue
    start_time: time
    end_time: time
    location: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]
    responsible_id: PositiveInt
    coorganizer_ids: list[PositiveInt] = Field(default_factory=list, max_length=50)
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=4000)] = ""

    @model_validator(mode="after")
    def validate_event(self):
        for value in (self.start_time, self.end_time):
            if value.tzinfo is not None or value.second or value.microsecond:
                raise ValueError("Укажите местное время с точностью до минут")
        if self.start_time >= self.end_time:
            raise ValueError("Время окончания должно быть позже времени начала")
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
