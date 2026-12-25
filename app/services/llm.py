from __future__ import annotations

import json
import logging

import httpx
from pydantic import ValidationError

from app.config import settings
from app.schemas import SummaryResult

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You are a meeting transcription summarizer. "
    'Return only a JSON object with the keys "summary" (one-sentence string), '
    '"key_points" (array of strings), and "todos" (array of strings).'
)


def _extract_json(text: str) -> dict | None:
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        return json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None


async def summarize_transcript(transcript: str) -> SummaryResult:
    if not settings.deepseek_api_key:
        raise RuntimeError("DEEPSEEK_API_KEY is not configured")

    url = f"{settings.deepseek_base_url.rstrip('/')}/chat/completions"
    payload = {
        "model": settings.deepseek_model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": transcript},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.2,
        "stream": False,
    }
    headers = {"Authorization": f"Bearer {settings.deepseek_api_key}"}

    async with httpx.AsyncClient(timeout=httpx.Timeout(30.0, connect=10.0)) as client:
        response = await client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        data = response.json()

    content = data["choices"][0]["message"]["content"]
    parsed = _parse_content(content)
    try:
        return SummaryResult.model_validate(parsed)
    except ValidationError as exc:
        raise ValueError(f"LLM returned unexpected JSON: {exc}") from exc


def _parse_content(content: str) -> dict:
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        extracted = _extract_json(content)
        if extracted is not None:
            return extracted
        raise ValueError("LLM returned non-JSON content")

