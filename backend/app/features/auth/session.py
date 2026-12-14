from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from app.database import Database
from app.models import User


class Profile(BaseModel):
    role: Literal["USER", "ADMIN"]
    id: int | None = None
    full_name: str


class LoginResult(BaseModel):
    token: str
    profile: Profile


def create_session(request: Request, profile: Profile) -> LoginResult:
    now = datetime.now(timezone.utc)
    lifetime = timedelta(days=1 if profile.role == "ADMIN" else 7)
    token = jwt.encode(
        {
            "sub": str(profile.id) if profile.role == "USER" else "admin",
            "role": profile.role,
            "iss": "event-calendar",
            "iat": now,
            "exp": now + lifetime,
        },
        request.app.state.settings.jwt_secret.get_secret_value(),
        algorithm="HS256",
    )
    return LoginResult(token=token, profile=profile)


def unauthorized(detail: str = "Войдите в календарь") -> HTTPException:
    return HTTPException(status_code=401, detail=detail, headers={"WWW-Authenticate": "Bearer"})


def get_profile(
    request: Request,
    db: Database,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))],
) -> Profile:
    if credentials is None:
        raise unauthorized()
    try:
        claims = jwt.decode(
            credentials.credentials,
            request.app.state.settings.jwt_secret.get_secret_value(),
            algorithms=["HS256"],
            issuer="event-calendar",
            options={"require": ["sub", "role", "iss", "iat", "exp"]},
        )
        if claims["role"] == "ADMIN" and claims["sub"] == "admin":
            return Profile(role="ADMIN", full_name="Администратор")
        if claims["role"] == "USER":
            user = db.get(User, int(claims["sub"]))
            if user:
                return Profile(role="USER", id=user.id, full_name=user.full_name)
    except (jwt.InvalidTokenError, ValueError):
        raise unauthorized("Сессия истекла. Войдите снова") from None
    raise unauthorized()


CurrentProfile = Annotated[Profile, Depends(get_profile)]


def require_admin(profile: CurrentProfile) -> None:
    if profile.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Доступно только администратору")


def require_user(profile: CurrentProfile) -> int:
    if profile.id is None:
        raise HTTPException(status_code=403, detail="Доступно только пользователю")
    return profile.id


CurrentUserId = Annotated[int, Depends(require_user)]
