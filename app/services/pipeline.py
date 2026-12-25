from __future__ import annotations

import asyncio
import logging
import random

from app.db import AsyncSessionLocal
from app.models import Task, utcnow
from app.services.llm import summarize_transcript

logger = logging.getLogger(__name__)

TRANSCRIPTS = [
    "会议开始后，我们先同步了本周的项目进度，并确认了三个待办事项。",
    "客户反馈当前版本存在两个体验问题，需要在下次迭代前完成修复。",
    "本次讨论确定了下一阶段的目标，并明确了各成员的负责范围和时间节点。",
]

TRANSCRIPTION_FAILURE_RATE = 0.2
MIN_TRANSCRIPTION_SECONDS = 5.0
MAX_TRANSCRIPTION_SECONDS = 15.0


async def process_task(task_id: str) -> None:
    async with AsyncSessionLocal() as session:
        task = await session.get(Task, task_id)
        if task is None:
            logger.warning("task not found task_id=%s", task_id)
            return
        if task.status != "pending":
            logger.info(
                "skip non-pending task task_id=%s status=%s", task_id, task.status
            )
            return

        task.status = "transcribing"
        task.stage = "transcribing"
        task.started_at = utcnow()
        task.updated_at = utcnow()
        await session.commit()
        logger.info("transcription started task_id=%s", task_id)

    await asyncio.sleep(
        random.uniform(MIN_TRANSCRIPTION_SECONDS, MAX_TRANSCRIPTION_SECONDS)
    )

    async with AsyncSessionLocal() as session:
        task = await session.get(Task, task_id)
        if task is None:
            logger.warning("task disappeared task_id=%s", task_id)
            return

        if random.random() < TRANSCRIPTION_FAILURE_RATE:
            task.status = "failed"
            task.stage = None
            task.error_message = "mock transcription failed"
            task.finished_at = utcnow()
            task.updated_at = utcnow()
            await session.commit()
            logger.info("transcription failed task_id=%s", task_id)
            return

        transcript = random.choice(TRANSCRIPTS)
        task.transcript = transcript
        task.status = "summarizing"
        task.stage = "summarizing"
        task.updated_at = utcnow()
        await session.commit()
        logger.info("transcription completed task_id=%s", task_id)

    try:
        summary = await summarize_transcript(transcript)
    except Exception as exc:
        async with AsyncSessionLocal() as session:
            task = await session.get(Task, task_id)
            if task is None:
                return
            task.status = "failed"
            task.stage = None
            task.error_message = f"summarization failed: {exc}"[:512]
            task.finished_at = utcnow()
            task.updated_at = utcnow()
            await session.commit()
        logger.warning("summarization failed task_id=%s error=%s", task_id, exc)
        return

    async with AsyncSessionLocal() as session:
        task = await session.get(Task, task_id)
        if task is None:
            return
        task.summary_json = summary.model_dump()
        task.status = "done"
        task.stage = None
        task.finished_at = utcnow()
        task.updated_at = utcnow()
        await session.commit()
    logger.info("task completed task_id=%s", task_id)


class TaskQueue:
    def __init__(self, worker_count: int = 3) -> None:
        self._queue: asyncio.Queue[str] = asyncio.Queue()
        self._worker_count = worker_count
        self._workers: list[asyncio.Task[None]] = []

    async def enqueue(self, task_id: str) -> None:
        await self._queue.put(task_id)

    async def _run_worker(self) -> None:
        while True:
            task_id = await self._queue.get()
            try:
                await process_task(task_id)
            except Exception:
                logger.exception("worker failed task_id=%s", task_id)
            finally:
                self._queue.task_done()

    def start(self) -> None:
        if self._workers:
            return
        self._workers = [
            asyncio.create_task(self._run_worker())
            for _ in range(self._worker_count)
        ]

    async def shutdown(self) -> None:
        for worker in self._workers:
            worker.cancel()
        await asyncio.gather(*self._workers, return_exceptions=True)
        self._workers = []


task_queue = TaskQueue()

