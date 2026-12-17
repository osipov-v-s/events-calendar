from typing import Annotated

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, StringConstraints
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert

from app.database import Database
from app.features.auth.session import CurrentUserId, unauthorized
from app.features.push.models import PushDevice
from app.models import User

router = APIRouter(prefix="/push", tags=["push"])


class DeviceToken(BaseModel):
    token: Annotated[str, StringConstraints(min_length=20, max_length=512, pattern=r"^\S+$")]


@router.put("/device", status_code=204)
def register_device(data: DeviceToken, user_id: CurrentUserId, db: Database, request: Request):
    if not request.app.state.push_enabled:
        raise HTTPException(status_code=503, detail="Мобильные уведомления ещё не настроены на сервере")
    # Регистрация устройства и архивирование пользователя могут прийти одновременно.
    active_user = select(User.id).where(User.id == user_id, User.is_deleted.is_(False)).with_for_update(read=True)
    if db.scalar(active_user) is None:
        raise unauthorized()
    statement = insert(PushDevice).values(token=data.token, user_id=user_id)
    db.execute(statement.on_conflict_do_update(index_elements=[PushDevice.token], set_={"user_id": user_id}))
    db.commit()
    return Response(status_code=204)


@router.post("/device/remove", status_code=204)
def remove_device(data: DeviceToken, user_id: CurrentUserId, db: Database):
    db.execute(delete(PushDevice).where(PushDevice.token == data.token, PushDevice.user_id == user_id))
    db.commit()
    return Response(status_code=204)
