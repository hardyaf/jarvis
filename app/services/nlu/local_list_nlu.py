from __future__ import annotations

import ast
import json
import logging
import re
from typing import Any

import httpx

from app.config import settings
from app.core.task_classifier import (
    INTENT_LIST_ADD,
    INTENT_LIST_CLEAR,
    INTENT_LIST_GET,
    INTENT_LIST_MARK_COMPLETE,
    INTENT_LIST_MARK_OPEN,
    INTENT_LIST_REMOVE,
)


logger = logging.getLogger(__name__)


def extract_list_fields_via_local_nlu(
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
        logger.debug("Local list NLU request failed: %s", exc)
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
        "You are a strict list-command field extractor for a home assistant.\n"
        "Return JSON only with keys: intent, list_name, item_text, items.\n"
        "Valid intent values: list_add, list_get, list_remove, list_mark_complete, list_mark_open, list_clear.\n"
        "Rules:\n"
        "- If a value is not present, omit the key.\n"
        "- items must be a JSON array of strings.\n"
        "- Do not invent values.\n"
        "- For multi-line bulleted list requests, extract all bullets into items.\n"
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


def _normalize_nlu_output(data: dict[str, Any]) -> dict[str, Any]:
    normalized: dict[str, Any] = {}
    intent = str(data.get("intent") or "").strip().lower()
    if intent in {
        INTENT_LIST_ADD,
        INTENT_LIST_GET,
        INTENT_LIST_REMOVE,
        INTENT_LIST_MARK_COMPLETE,
        INTENT_LIST_MARK_OPEN,
        INTENT_LIST_CLEAR,
    }:
        normalized["intent"] = intent

    list_name = str(data.get("list_name") or "").strip()
    if list_name:
        normalized["list_name"] = list_name

    items: list[str] = []

    raw_item_text = data.get("item_text")
    if isinstance(raw_item_text, list):
        items.extend(str(item).strip() for item in raw_item_text if str(item).strip())
    elif isinstance(raw_item_text, str):
        item_text = raw_item_text.strip()
        if item_text:
            parsed_arrayish = _try_parse_arrayish_string(item_text)
            if parsed_arrayish:
                items.extend(parsed_arrayish)
            else:
                normalized["item_text"] = item_text

    items_value = data.get("items")
    if isinstance(items_value, list):
        items.extend(str(item).strip() for item in items_value if str(item).strip())
    elif isinstance(items_value, str):
        parsed_arrayish = _try_parse_arrayish_string(items_value)
        if parsed_arrayish:
            items.extend(parsed_arrayish)
        else:
            items.extend(piece.strip() for piece in re.split(r"\n|,|;", items_value) if piece.strip())

    if items:
        deduped_items: list[str] = []
        seen: set[str] = set()
        for item in items:
            key = item.lower()
            if key in seen:
                continue
            seen.add(key)
            deduped_items.append(item)
        items = deduped_items
    if items:
        normalized["items"] = items

    return normalized


def _try_parse_arrayish_string(value: str) -> list[str]:
    text = value.strip()
    if not (text.startswith("[") and text.endswith("]")):
        return []
    try:
        loaded = json.loads(text)
    except Exception:
        try:
            loaded = ast.literal_eval(text)
        except Exception:
            return []
    if not isinstance(loaded, list):
        return []
    return [str(item).strip() for item in loaded if str(item).strip()]
