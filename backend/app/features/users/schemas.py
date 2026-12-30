import re
from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints

from app.roles import UserRole


def normalize_phone(value: str) -> str:
    if not re.fullmatch(r"[+0-9()\s-]+", value):
        raise ValueError("Введите номер в формате +7 (999) 123-45-67")
    digits = re.sub(r"[^0-9]", "", value)
    if len(digits) == 10 and "+" not in value:
        return "+7" + digits
    if len(digits) == 11 and (digits.startswith("7") or (digits.startswith("8") and "+" not in value)):
        return "+7" + digits[1:]
    raise ValueError("Введите номер в формате +7 (999) 123-45-67")


Phone = Annotated[str, StringConstraints(strip_whitespace=True, max_length=32), AfterValidator(normalize_phone)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


def validate_birthday(value):
    try:
        datetime.strptime("2000-" + value, "%Y-%m-%d")
    except ValueError:
        raise ValueError("Укажите корректный день и месяц рождения")
    return value


class UserFields(BaseModel):
    birthday: (
        Annotated[str, StringConstraints(pattern=r"^\d{2}-\d{2}$"), AfterValidator(validate_birthday)] | None
    ) = None
    last_name: Name
    first_name: Name
    middle_name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)] = ""
    phone: Phone
    password: Annotated[str, StringConstraints(min_length=6, max_length=256)] | None = None


class UserCreate(UserFields):
    role: UserRole = "USER"


class UserUpdate(UserFields):
    role: UserRole


class Person(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str


class DirectoryPerson(Person):
    phone: str


class ManagedUser(DirectoryPerson):
    birthday: str | None
    last_name: str
    first_name: str
    middle_name: str
    role: UserRole
