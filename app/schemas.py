from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class UploadResponse(BaseModel):
    recording_id: str
    task_id: str
    status: Literal["pending"] = "pending"


class SummaryResult(BaseModel):
    summary: str
    key_points: list[str]
    todos: list[str]


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    recording_id: str
    status: str
    stage: str | None
    error_message: str | None
    retry_count: int
    auto_retry_count: int
    created_at: datetime
    updated_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class RecordingListItem(BaseModel):
    id: str
    file_name: str
    file_size: int
    extension: str
    created_at: datetime
    latest_task_status: str
    latest_task_stage: str | None


class RecordingDetail(RecordingListItem):
    transcript: str | None
    summary: SummaryResult | None


class RecordingListResponse(BaseModel):
    items: list[RecordingListItem]
    total: int
    page: int
    page_size: int


class ErrorDetail(BaseModel):
    code: str
    message: str
    detail: str | None = None


class ErrorResponse(BaseModel):
    error: ErrorDetail

