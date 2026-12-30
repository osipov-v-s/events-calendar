"""Вложения сохраняются в той же транзакции, что и мероприятие."""

import base64
import re
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Response

from app.database import Database
from app.features.auth.session import CurrentProfile

from .models import Attachment

router = APIRouter(prefix="/calendar", tags=["calendar"])


def update_files(event, data, policy):
    if data.keep_files is not None:
        event.files = [file for file in event.files if file.id in data.keep_files]
    if len(event.files) + len(data.uploads) > 15:
        raise HTTPException(422, "В мероприятии может быть до 15 файлов.")
    total = 0
    for upload in data.uploads:
        name = upload.name.strip()
        if not name or name in (".", "..") or re.search(r"[\\/:\x00-\x1f]", name) or name.endswith("."):
            raise HTTPException(422, "Недопустимое имя файла.")
        if set(name.lower().split(".")[1:]).intersection(policy.blocked):
            raise HTTPException(422, f"Запрещённое расширение файла «{name}».")
        # Не декодируем заведомо слишком большой файл в дополнительный буфер.
        remaining = policy.max_mb * 1024**2 - total
        if len(upload.data) > 4 * ((remaining + 2) // 3):
            raise HTTPException(413, f"Общий размер новых файлов не должен превышать {policy.max_mb} МБ.")
        try:
            content = base64.b64decode(upload.data, validate=True)
        except ValueError:
            raise HTTPException(422, "Ошибка чтения вложения.")
        total += len(content)
        if total > policy.max_mb * 1024**2:
            raise HTTPException(413, f"Общий размер новых файлов не должен превышать {policy.max_mb} МБ.")
        event.files.append(Attachment(name=name, size=len(content), content=content))


@router.get("/files/{file_id}")
def download(file_id: int, db: Database, profile: CurrentProfile):
    file = db.get(Attachment, file_id)
    if not file:
        raise HTTPException(404, "Файл не найден.")
    return Response(
        file.content,
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": "attachment; filename*=UTF-8''" + quote(file.name),
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
