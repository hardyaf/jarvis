from __future__ import annotations

from typing import Any

import httpx

from app.config import settings
from app.tools.calendar import service as jarvis_calendar_service
from app.tools.lists import service as jarvis_lists_service

BACKEND_JARVIS = "jarvis"
BACKEND_MOLTBOT = "moltbot"
SUPPORTED_BACKENDS = {BACKEND_JARVIS, BACKEND_MOLTBOT}


def _normalize_backend(raw_backend: str | None) -> str:
    backend = str(raw_backend or "").strip().lower()
    if backend in SUPPORTED_BACKENDS:
        return backend
    return BACKEND_JARVIS


def _lists_backend() -> str:
    return _normalize_backend(settings.lists_backend)


def _calendar_backend() -> str:
    return _normalize_backend(settings.calendar_backend)


def _moltbot_error(tool: str, message: str, details: str | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "status": "error",
        "backend": BACKEND_MOLTBOT,
        "tool": tool,
        "message": message,
    }
    if details:
        payload["details"] = details
    return payload


def _invoke_moltbot_tool(tool: str, args: dict[str, Any]) -> dict[str, Any] | Any:
    base_url = str(settings.moltbot_bridge_url or "").strip()
    if not base_url:
        return _moltbot_error(tool, "MOLTBOT_BRIDGE_URL is not set.")

    token = str(settings.moltbot_bridge_token or "").strip()
    headers: dict[str, str] = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    url = f"{base_url.rstrip('/')}/tools/invoke"
    payload = {"tool": tool, "args": args}

    try:
        response = httpx.post(
            url,
            json=payload,
            headers=headers,
            timeout=settings.moltbot_bridge_timeout_seconds,
        )
        response.raise_for_status()
    except httpx.TimeoutException:
        return _moltbot_error(tool, "Moltbot bridge request timed out.")
    except httpx.HTTPStatusError as exc:
        details = exc.response.text.strip()
        return _moltbot_error(
            tool,
            f"Moltbot bridge returned HTTP {exc.response.status_code}.",
            details=details[:500] if details else None,
        )
    except Exception as exc:
        return _moltbot_error(tool, f"Moltbot bridge request failed: {exc}")

    try:
        body = response.json()
    except ValueError:
        raw = response.text.strip()
        return _moltbot_error(
            tool,
            "Moltbot bridge response is not valid JSON.",
            details=raw[:500] if raw else None,
        )

    if isinstance(body, dict) and "result" in body:
        return body["result"]
    return body


def _to_dict_result(tool: str, result: dict[str, Any] | Any) -> dict[str, Any]:
    if isinstance(result, dict):
        details = result.get("details")
        if isinstance(details, dict):
            return details
        return result
    return _moltbot_error(
        tool,
        "Moltbot bridge returned an unsupported payload shape.",
        details=str(result),
    )


def add_list_item(list_name: str, item_text: str, quantity: str | None = None) -> dict[str, Any]:
    if _lists_backend() == BACKEND_JARVIS:
        return jarvis_lists_service.add_list_item(list_name, item_text, quantity)
    result = _invoke_moltbot_tool(
        "lists.add_list_item",
        {"list_name": list_name, "item_text": item_text, "quantity": quantity},
    )
    return _to_dict_result("lists.add_list_item", result)


def get_list_items(list_name: str) -> dict[str, Any]:
    if _lists_backend() == BACKEND_JARVIS:
        return jarvis_lists_service.get_list_items(list_name)
    result = _invoke_moltbot_tool("lists.get_list_items", {"list_name": list_name})
    return _to_dict_result("lists.get_list_items", result)


def remove_list_item(list_name: str, item_text: str) -> dict[str, Any]:
    if _lists_backend() == BACKEND_JARVIS:
        return jarvis_lists_service.remove_list_item(list_name, item_text)
    result = _invoke_moltbot_tool(
        "lists.remove_list_item",
        {"list_name": list_name, "item_text": item_text},
    )
    return _to_dict_result("lists.remove_list_item", result)


def mark_list_item_complete(list_name: str, item_text: str) -> dict[str, Any]:
    if _lists_backend() == BACKEND_JARVIS:
        return jarvis_lists_service.mark_list_item_complete(list_name, item_text)
    result = _invoke_moltbot_tool(
        "lists.mark_list_item_complete",
        {"list_name": list_name, "item_text": item_text},
    )
    return _to_dict_result("lists.mark_list_item_complete", result)


def mark_list_item_open(list_name: str, item_text: str) -> dict[str, Any]:
    if _lists_backend() == BACKEND_JARVIS:
        return jarvis_lists_service.mark_list_item_open(list_name, item_text)
    result = _invoke_moltbot_tool(
        "lists.mark_list_item_open",
        {"list_name": list_name, "item_text": item_text},
    )
    return _to_dict_result("lists.mark_list_item_open", result)


def clear_list_items(list_name: str, status: str | None = None) -> dict[str, Any]:
    if _lists_backend() == BACKEND_JARVIS:
        return jarvis_lists_service.clear_list_items(list_name, status=status)
    result = _invoke_moltbot_tool(
        "lists.clear_list_items",
        {"list_name": list_name, "status": status},
    )
    return _to_dict_result("lists.clear_list_items", result)


def delete_list(list_name: str) -> dict[str, Any]:
    if _lists_backend() == BACKEND_JARVIS:
        return jarvis_lists_service.delete_list(list_name)
    result = _invoke_moltbot_tool("lists.delete_list", {"list_name": list_name})
    return _to_dict_result("lists.delete_list", result)


def get_calendar_summary(person_name: str | None = None) -> str:
    if _calendar_backend() == BACKEND_JARVIS:
        return jarvis_calendar_service.get_calendar_summary(person_name)

    result = _invoke_moltbot_tool("calendar.get_calendar_summary", {"person_name": person_name})
    if isinstance(result, str):
        return result
    if isinstance(result, dict):
        details = result.get("details")
        if isinstance(details, dict):
            result = details
        if "summary" in result and isinstance(result["summary"], str):
            return result["summary"]
        if result.get("status") == "error":
            return str(result.get("message", "Calendar backend error."))
    return "Calendar backend returned an unexpected response."


def get_calendar_view(person_name: str | None = None, window: str = "daily") -> dict[str, Any]:
    if _calendar_backend() == BACKEND_JARVIS:
        return jarvis_calendar_service.get_calendar_view(person_name=person_name, window=window)

    result = _invoke_moltbot_tool(
        "calendar.get_calendar_view",
        {"person_name": person_name, "window": window},
    )
    return _to_dict_result("calendar.get_calendar_view", result)


def add_calendar_event(
    title: str,
    subject: str,
    invitees: list[str],
    start_at: str,
    end_at: str | None = None,
    person_name: str | None = None,
) -> dict[str, Any]:
    if _calendar_backend() == BACKEND_JARVIS:
        return jarvis_calendar_service.add_calendar_event(
            title=title,
            subject=subject,
            invitees=invitees,
            start_at=start_at,
            end_at=end_at,
            person_name=person_name,
        )

    result = _invoke_moltbot_tool(
        "calendar.add_calendar_event",
        {
            "title": title,
            "subject": subject,
            "invitees": invitees,
            "start_at": start_at,
            "end_at": end_at,
            "person_name": person_name,
        },
    )
    return _to_dict_result("calendar.add_calendar_event", result)
