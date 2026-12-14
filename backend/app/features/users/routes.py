from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.database import Database
from app.features.auth.session import require_admin
from app.features.users.schemas import DirectoryPerson, UserCreate
from app.models import User

router = APIRouter(prefix="/users", tags=["users"], dependencies=[Depends(require_admin)])


@router.get("", response_model=list[DirectoryPerson])
def list_users(db: Database):
    return db.scalars(select(User).order_by(User.last_name, User.first_name, User.middle_name, User.id)).all()


@router.post("", response_model=DirectoryPerson, status_code=201)
def create_user(data: UserCreate, db: Database):
    user = User(**data.model_dump())
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if db.scalar(select(User.id).where(User.phone == data.phone)) is not None:
            raise HTTPException(status_code=409, detail="Этот номер уже зарегистрирован") from exc
        raise
    db.refresh(user)
    return user
