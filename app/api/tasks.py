from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app import models
from app.db import get_db
from app.schemas import TaskOut
from app.services.pipeline import task_queue

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.get("/{task_id}", response_model=TaskOut)
async def get_task(task_id: str, db: AsyncSession = Depends(get_db)) -> models.Task:
    task = await db.get(models.Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="task not found")
    return task


@router.post("/{task_id}/retry", response_model=TaskOut)
async def retry_task(
    task_id: str,
    db: AsyncSession = Depends(get_db),
) -> models.Task:
    task = await db.get(models.Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="task not found")
    if task.status != "failed":
        raise HTTPException(
            status_code=409,
            detail=f"task status is '{task.status}', only failed tasks can be retried",
        )

    task.status = "pending"
    task.stage = None
    task.error_message = None
    task.finished_at = None
    task.retry_count += 1
    task.auto_retry_count = 0
    task.updated_at = models.utcnow()
    await db.commit()
    await task_queue.enqueue(task_id)
    logger.info("task retried task_id=%s", task_id)
    return task


