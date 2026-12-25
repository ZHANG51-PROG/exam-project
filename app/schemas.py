from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class UploadResponse(BaseModel):
    recording_id: str
    task_id: str
    status: Literal["pending"] = "pending"


class SummaryResult(BaseModel):
    summary: str
    key_points: list[str]
    todos: list[str]


class ErrorDetail(BaseModel):
    code: str
    message: str
    detail: str | None = None


class ErrorResponse(BaseModel):
    error: ErrorDetail

