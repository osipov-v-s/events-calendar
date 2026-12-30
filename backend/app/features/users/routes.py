from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from app.database import Database
from app.features.auth.session import require_moderator_or_admin
from app.features.events.birthdays import sync_birthdays
from app.features.events.queries import calendar_now
from app.features.push.models import PushDelivery, PushDevice
from app.features.users.schemas import ManagedUser, UserCreate, UserUpdate
from app.models import User

router = APIRouter(prefix="/users", tags=["users"], dependencies=[Depends(require_moderator_or_admin)])


@router.get("", response_model=list[ManagedUser])
def list_users(db: Database):
    query = select(User).where(User.is_deleted.is_(False))
    return db.scalars(query.order_by(User.last_name, User.first_name, User.middle_name, User.id)).all()


def get_user_or_404(db: Database, user_id: int) -> User:
    user = db.scalar(select(User).where(User.id == user_id, User.is_deleted.is_(False)).with_for_update())
    if user is None:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    return user


def revoke_access(db: Database, user: User) -> None:
    user.session_version = uuid4().hex
    db.execute(delete(PushDevice).where(PushDevice.user_id == user.id))
    db.execute(delete(PushDelivery).where(PushDelivery.user_id == user.id))


def commit_user(db: Database, request: Request, phone: str, user_id: int | None = None) -> None:
    try:
        db.flush()
        sync_birthdays(db, calendar_now(request).date())
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        found = db.scalar(select(User.id).where(User.phone == phone))
        if found is not None and found != user_id:
            raise HTTPException(status_code=409, detail="Этот номер уже зарегистрирован") from exc
        raise


def moderator_password(data: UserCreate | UserUpdate, request: Request, current: str | None = None) -> str | None:
    if data.role == "USER":
        return None
    if data.password is not None:
        return request.app.state.password_hasher.hash(data.password)
    if current is None:
        raise HTTPException(status_code=422, detail="Задайте пароль модератора от 6 символов")
    return current


@router.post("", response_model=ManagedUser, status_code=201)
def create_user(data: UserCreate, db: Database, request: Request):
    user = User(**data.model_dump(exclude={"password"}), password_hash=moderator_password(data, request))
    db.add(user)
    commit_user(db, request, data.phone)
    return user


@router.put("/{user_id}", response_model=ManagedUser)
def update_user(user_id: int, data: UserUpdate, db: Database, request: Request):
    user = get_user_or_404(db, user_id)
    password_hash = moderator_password(data, request, user.password_hash)
    if user.phone != data.phone or (
        data.role == "MODERATOR" and (user.role != data.role or data.password is not None)
    ):
        # Старый вход по телефону не должен наследовать новые права или получать push.
        revoke_access(db, user)
    for field, value in data.model_dump(exclude={"password"}, exclude_unset=True).items():
        setattr(user, field, value)
    user.password_hash = password_hash
    commit_user(db, request, data.phone, user_id)
    return user


@router.delete("/{user_id}", status_code=204)
def delete_user(user_id: int, db: Database, request: Request):
    user = get_user_or_404(db, user_id)
    # Сохраняем исходные назначения и связи с мероприятиями для отчётов.
    user.is_deleted = True
    revoke_access(db, user)
    sync_birthdays(db, calendar_now(request).date())
    db.commit()
    return Response(status_code=204)
