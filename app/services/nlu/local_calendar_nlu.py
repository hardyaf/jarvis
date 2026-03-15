from __future__ import annotations

import json
import logging
import re
from typing import Any

import httpx

from app.config import settings


logger = logging.getLogger(__name__)


def extract_calendar_fields_via_local_nlu(
    text: str,
    context: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    if not settings.local_nlu_enabled:
        return None

    model = (settings.local_nlu_model or "").strip()
    if not model:
        return None

    prompt = _build_prompt(text=text, context=context or {})
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "format": "json",
        "options": {"temperature": 0},
    }
    url = f"{settings.local_model_url.rstrip('/')}/api/generate"

    try:
        response = httpx.post(
            url,
            json=payload,
            timeout=settings.local_nlu_timeout_seconds,
        )
        response.raise_for_status()
        data = response.json()
    except Exception as exc:
        logger.debug("Local NLU request failed: %s", exc)
        return None

    raw_output = str(data.get("response") or "").strip()
    if not raw_output:
        return None

    parsed = _parse_json_object(raw_output)
    if not isinstance(parsed, dict):
        return None

    normalized = _normalize_nlu_output(parsed)
    if not normalized:
        return None
    return normalized


def _build_prompt(text: str, context: dict[str, Any]) -> str:
    context_json = json.dumps(context, ensure_ascii=True)
    return (
        "You are a strict calendar command field extractor.\n"
        "Return JSON only with keys: title, subject, invitees, start_at, end_at, person_name.\n"
        "Rules:\n"
        "- If a value is not present, omit the key.\n"
        "- invitees must be a JSON array of strings.\n"
        "- Do not invent values.\n"
        "- Keep dates/times exactly as provided by the user when possible.\n"
        f"Context: {context_json}\n"
        f"User text: {text}\n"
        "JSON:"
    )


def _parse_json_object(raw: str) -> dict[str, Any] | None:
    try:
        loaded = json.loads(raw)
        if isinstance(loaded, dict):
            return loaded
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{.*\}", raw, flags=re.DOTALL)
    if not match:
        return None
    candidate = match.group(0).strip()
    try:
        loaded = json.loads(candidate)
        if isinstance(loaded, dict):
            return loaded
    except json.JSONDecodeError:
        return None
    return None


def _normalize_nlu_output(data: dict[str, Any]) -> dict[str, Any]:
    normalized: dict[str, Any] = {}
    key_map = {
        "title": "title",
        "subject": "subject",
        "description": "subject",
        "invitees": "invitees",
        "invitee": "invitees",
        "start_at": "start_at",
        "start": "start_at",
        "when": "start_at",
        "end_at": "end_at",
        "end": "end_at",
        "person_name": "person_name",
        "person": "person_name",
        "for": "person_name",
    }

    for raw_key, value in data.items():
        canonical = key_map.get(str(raw_key).strip().lower())
        if not canonical:
            continue
        if canonical == "invitees":
            if isinstance(value, list):
                invitees = [str(item).strip() for item in value if str(item).strip()]
            else:
                invitees = [
                    piece.strip()
                    for piece in str(value).replace(" and ", ",").split(",")
                    if piece.strip()
                ]
            if invitees:
                normalized["invitees"] = invitees
            continue

        text_value = str(value).strip()
        if text_value:
            normalized[canonical] = text_value

    return normalized

