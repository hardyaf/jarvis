from __future__ import annotations

import json
import logging
import re
from typing import Any

import httpx

from app.config import settings
from app.core.task_classifier import (
    INTENT_CALENDAR_ADD_EVENT,
    INTENT_CALENDAR_VIEW,
    INTENT_LIST_ADD,
    INTENT_LIST_CLEAR,
    INTENT_LIST_GET,
    INTENT_LIST_MARK_COMPLETE,
    INTENT_LIST_MARK_OPEN,
    INTENT_LIST_REMOVE,
    INTENT_UNKNOWN,
)
from app.core.function_intent_classifier import (
    CATEGORY_CALENDAR,
    CATEGORY_LIST,
    CATEGORY_UNKNOWN,
)


logger = logging.getLogger(__name__)

_ALLOWED_CATEGORIES = {CATEGORY_CALENDAR, CATEGORY_LIST, CATEGORY_UNKNOWN}
_ALLOWED_INTENTS = {
    INTENT_CALENDAR_ADD_EVENT,
    INTENT_CALENDAR_VIEW,
    INTENT_LIST_ADD,
    INTENT_LIST_GET,
    INTENT_LIST_REMOVE,
    INTENT_LIST_MARK_COMPLETE,
    INTENT_LIST_MARK_OPEN,
    INTENT_LIST_CLEAR,
    INTENT_UNKNOWN,
}


def infer_family_intent_via_local_nlu(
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
        logger.debug("Local intent NLU request failed: %s", exc)
        return None

    raw_output = str(data.get("response") or "").strip()
    if not raw_output:
        return None

    parsed = _parse_json_object(raw_output)
    if not isinstance(parsed, dict):
        return None

    normalized = _normalize_output(parsed)
    if not normalized:
        return None
    return normalized


def _build_prompt(text: str, context: dict[str, Any]) -> str:
    context_json = json.dumps(context, ensure_ascii=True)
    return (
        "You are a strict command intent router for a home assistant.\n"
        "Return JSON only with keys: category, intent, rewritten_command.\n"
        "Valid category values: calendar, list, unknown.\n"
        "Valid intent values: calendar_add_event, calendar_view, list_add, list_get, list_remove, list_mark_complete, list_mark_open, list_clear, unknown.\n"
        "Use rewritten_command only when you can confidently rewrite to a short deterministic command.\n"
        "If uncertain, return category='unknown' and intent='unknown'.\n"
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
    except json.JSONDecodeError:
        return None
    if isinstance(loaded, dict):
        return loaded
    return None


def _normalize_output(data: dict[str, Any]) -> dict[str, Any] | None:
    category = str(data.get("category") or "").strip().lower() or CATEGORY_UNKNOWN
    intent = str(data.get("intent") or "").strip().lower() or INTENT_UNKNOWN
    rewritten = str(data.get("rewritten_command") or "").strip()

    if category not in _ALLOWED_CATEGORIES:
        category = CATEGORY_UNKNOWN
    if intent not in _ALLOWED_INTENTS:
        intent = INTENT_UNKNOWN

    result = {
        "category": category,
        "intent": intent,
    }
    if rewritten:
        result["rewritten_command"] = rewritten
    return result
