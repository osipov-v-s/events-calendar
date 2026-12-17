import secrets
from typing import Annotated

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, StringConstraints
from sqlalchemy import select

from app.database import Database
from app.features.auth.session import CurrentProfile, LoginResult, Profile, create_session, profile_for_user, unauthorized
from app.features.users.schemas import Phone
from app.models import User

router = APIRouter(prefix="/auth", tags=["auth"])


class PhoneLogin(BaseModel):
    phone: Phone
    password: Annotated[str, StringConstraints(min_length=1, max_length=256)] | None = None


class AdminLogin(BaseModel):
    login: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    password: Annotated[str, StringConstraints(min_length=1, max_length=256)]


@router.post("/phone", response_model=LoginResult)
def login_by_phone(data: PhoneLogin, request: Request, db: Database) -> LoginResult:
    user = db.scalar(select(User).where(User.phone == data.phone, User.is_deleted.is_(False)))
    if user is None:
        raise unauthorized("Номер не найден. Обратитесь к администратору")
    if user.role == "MODERATOR":
        if data.password is None:
            raise HTTPException(status_code=403, detail="Введите пароль модератора")
        if not user.password_hash or not request.app.state.password_hasher.verify(data.password, user.password_hash):
            raise unauthorized("Неверный пароль")
    return create_session(request, profile_for_user(user), user.session_version)


@router.post("/admin", response_model=LoginResult)
def login_admin(data: AdminLogin, request: Request) -> LoginResult:
    state = request.app.state
    matching_password = state.password_hasher.verify(data.password, state.admin_password_hash)
    matching_login = secrets.compare_digest(data.login.encode(), state.settings.admin_login.encode())
    if not (matching_login and matching_password):
        raise unauthorized("Неверный логин или пароль")
    return create_session(request, Profile(role="ADMIN", full_name="Администратор"))


@router.get("/me", response_model=Profile)
def current_profile(profile: CurrentProfile) -> Profile:
    return profile
