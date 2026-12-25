from __future__ import annotations

import logging
import uuid
from pathlib import Path

import aiofiles
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app import models
from app.config import settings
from app.db import get_db
from app.schemas import UploadResponse
from app.services.pipeline import task_queue

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/recordings", tags=["recordings"])


@router.post("", response_model=UploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_recording(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
) -> UploadResponse:
    if not file.filename:
        raise HTTPException(status_code=400, detail="filename is required")

    extension = Path(file.filename).suffix.lstrip(".").lower()
    if extension not in settings.allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail=(
                f"unsupported extension '{extension}', "
                f"allowed: {sorted(settings.allowed_extensions)}"
            ),
        )

    recording_id = uuid.uuid4().hex
    task_id = uuid.uuid4().hex
    target = settings.upload_dir / f"{recording_id}.{extension}"
    settings.upload_dir.mkdir(parents=True, exist_ok=True)

    size = 0
    too_large = False
    async with aiofiles.open(target, "wb") as out:
        while chunk := await file.read(1024 * 1024):
            size += len(chunk)
            if size > settings.max_upload_size:
                too_large = True
                break
            await out.write(chunk)

    if too_large:
        target.unlink(missing_ok=True)
        raise HTTPException(status_code=413, detail="file size exceeds 50MB")

    recording = models.Recording(
        id=recording_id,
        file_name=file.filename,
        file_path=str(target),
        file_size=size,
        extension=extension,
    )
    task = models.Task(id=task_id, recording_id=recording_id, status="pending")
    db.add(recording)
    db.add(task)

    try:
        await db.commit()
    except Exception:
        target.unlink(missing_ok=True)
        raise

    logger.info("recording uploaded recording_id=%s task_id=%s", recording_id, task_id)
    await task_queue.enqueue(task_id)
    return UploadResponse(recording_id=recording_id, task_id=task_id)

