from __future__ import annotations

import json
import logging
import uuid
from pathlib import Path

import aiofiles
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import delete as sa_delete
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app import models
from app.config import settings
from app.db import get_db
from app.schemas import (
    RecordingDetail,
    RecordingListItem,
    RecordingListResponse,
    SummaryResult,
    UploadResponse,
)
from app.services.llm import stream_summarize
from app.services.pipeline import task_queue

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/recordings", tags=["recordings"])


def latest_task(recording: models.Recording) -> models.Task | None:
    if not recording.tasks:
        return None
    return max(recording.tasks, key=lambda task: task.created_at)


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


@router.get("", response_model=RecordingListResponse)
async def list_recordings(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> RecordingListResponse:
    total = await db.scalar(select(func.count()).select_from(models.Recording))
    result = await db.scalars(
        select(models.Recording)
        .options(selectinload(models.Recording.tasks))
        .order_by(models.Recording.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    recordings = result.all()

    items = []
    for recording in recordings:
        task = latest_task(recording)
        items.append(
            RecordingListItem(
                id=recording.id,
                file_name=recording.file_name,
                file_size=recording.file_size,
                extension=recording.extension,
                created_at=recording.created_at,
                latest_task_status=task.status if task else "pending",
                latest_task_stage=task.stage if task else None,
            )
        )
    return RecordingListResponse(
        items=items,
        total=total or 0,
        page=page,
        page_size=page_size,
    )


@router.get("/{recording_id}", response_model=RecordingDetail)
async def get_recording(
    recording_id: str,
    db: AsyncSession = Depends(get_db),
) -> RecordingDetail:
    recording = await db.scalar(
        select(models.Recording)
        .options(selectinload(models.Recording.tasks))
        .where(models.Recording.id == recording_id)
    )
    if recording is None:
        raise HTTPException(status_code=404, detail="recording not found")

    task = latest_task(recording)
    transcript = task.transcript if task else None
    summary = (
        SummaryResult.model_validate(task.summary_json)
        if task and task.summary_json
        else None
    )
    return RecordingDetail(
        id=recording.id,
        file_name=recording.file_name,
        file_size=recording.file_size,
        extension=recording.extension,
        created_at=recording.created_at,
        latest_task_status=task.status if task else "pending",
        latest_task_stage=task.stage if task else None,
        transcript=transcript,
        summary=summary,
    )


@router.get("/{recording_id}/summary/stream")
async def stream_recording_summary(
    recording_id: str,
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    recording = await db.scalar(
        select(models.Recording)
        .options(selectinload(models.Recording.tasks))
        .where(models.Recording.id == recording_id)
    )
    if recording is None:
        raise HTTPException(status_code=404, detail="recording not found")

    task = latest_task(recording)
    if task is None or not task.transcript:
        raise HTTPException(status_code=409, detail="transcript is not ready")

    headers = {
        "Cache-Control": "no-cache",
        "X-Accel-Buffering": "no",
    }

    async def stored_summary():
        event = {"type": "done", "summary": task.summary_json}
        yield f"event: done\ndata: {json.dumps(event, ensure_ascii=False)}\n\n"

    if task.summary_json:
        return StreamingResponse(
            stored_summary(), media_type="text/event-stream", headers=headers
        )

    async def generate():
        try:
            async for event in stream_summarize(task.transcript):
                yield f"event: {event['type']}\ndata: {json.dumps(event, ensure_ascii=False)}\n\n"
        except Exception as exc:
            error = {"error": str(exc)}
            yield f"event: error\ndata: {json.dumps(error, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        generate(), media_type="text/event-stream", headers=headers
    )


@router.delete("/{recording_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_recording(
    recording_id: str,
    db: AsyncSession = Depends(get_db),
) -> None:
    recording = await db.get(models.Recording, recording_id)
    if recording is None:
        raise HTTPException(status_code=404, detail="recording not found")

    file_path = recording.file_path
    await db.execute(
        sa_delete(models.Recording).where(models.Recording.id == recording_id)
    )
    await db.commit()
    Path(file_path).unlink(missing_ok=True)
    logger.info("recording deleted recording_id=%s", recording_id)



