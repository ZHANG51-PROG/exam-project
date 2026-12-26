import uuid

from sqlalchemy import select

from app.db import AsyncSessionLocal
from app.models import Recording, Task
from app.schemas import SummaryResult
from app.services import pipeline


def _make_task():
    recording_id = uuid.uuid4().hex
    task_id = uuid.uuid4().hex
    return recording_id, task_id


async def test_task_retries_then_fails(monkeypatch):
    monkeypatch.setattr(pipeline, "TRANSCRIPTION_FAILURE_RATE", 1.0)
    monkeypatch.setattr(pipeline, "MIN_TRANSCRIPTION_SECONDS", 0.01)
    monkeypatch.setattr(pipeline, "MAX_TRANSCRIPTION_SECONDS", 0.02)
    monkeypatch.setattr(pipeline, "RETRY_BACKOFF_BASE_SECONDS", 0.01)

    recording_id, task_id = _make_task()
    async with AsyncSessionLocal() as session:
        session.add(
            Recording(
                id=recording_id,
                file_name="x.wav",
                file_path="x",
                file_size=1,
                extension="wav",
            )
        )
        session.add(Task(id=task_id, recording_id=recording_id, status="pending"))
        await session.commit()

    await pipeline.process_task(task_id)

    async with AsyncSessionLocal() as session:
        task = (
            await session.execute(select(Task).where(Task.id == task_id))
        ).scalar_one()
        assert task.status == "failed"
        assert task.auto_retry_count == 3


async def test_task_completes_with_summary(monkeypatch):
    monkeypatch.setattr(pipeline, "TRANSCRIPTION_FAILURE_RATE", 0.0)
    monkeypatch.setattr(pipeline, "MIN_TRANSCRIPTION_SECONDS", 0.01)
    monkeypatch.setattr(pipeline, "MAX_TRANSCRIPTION_SECONDS", 0.02)

    async def fake_summary(transcript: str) -> SummaryResult:
        return SummaryResult(summary="summary", key_points=["point"], todos=["todo"])

    monkeypatch.setattr(pipeline, "summarize_transcript", fake_summary)

    recording_id, task_id = _make_task()
    async with AsyncSessionLocal() as session:
        session.add(
            Recording(
                id=recording_id,
                file_name="x.wav",
                file_path="x",
                file_size=1,
                extension="wav",
            )
        )
        session.add(Task(id=task_id, recording_id=recording_id, status="pending"))
        await session.commit()

    await pipeline.process_task(task_id)

    async with AsyncSessionLocal() as session:
        task = (
            await session.execute(select(Task).where(Task.id == task_id))
        ).scalar_one()
        assert task.status == "done"
        assert task.summary_json["summary"] == "summary"
        assert task.transcript

