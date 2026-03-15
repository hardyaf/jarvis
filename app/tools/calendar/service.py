from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from app.config import settings
from app.services.google.calendar_events import (
    AMBIGUOUS_MERIDIEM_PREFIX,
    create_google_calendar_event,
)
from app.services.google.calendar_sync import read_google_calendar_events
from app.services.permissions.service import load_google_permissions


def get_calendar_summary(person_name: str | None = None):
    return get_calendar_view(person_name=person_name, window="daily")["summary"]


def get_calendar_view(person_name: str | None = None, window: str = "daily") -> dict:
    selected_people = _resolve_calendar_people(person_name)
    single_person_mode = person_name is not None
    timezone_name = _calendar_display_timezone()
    window_days = _window_days(window)
    live_result = read_google_calendar_events(
        person_names=selected_people or None,
        window_days=window_days,
    )
    people_payload = live_result.get("people", [])
    total_entries = sum(len(person.get("events", [])) for person in people_payload)

    if single_person_mode:
        selected_person = selected_people[0] if selected_people else (person_name or "Unknown")
        lines = [f"{selected_person}'s {window} calendar:"]
        person_payload = _find_person_payload(people_payload, selected_person)
        if person_payload is None:
            lines.append("- No events found in this range.")
        else:
            if person_payload.get("error"):
                lines.append(f"- Error: {person_payload['error']}")
            person_events = _sort_events(person_payload.get("events", []))
            for event in person_events:
                weekday_suffix = _event_weekday_suffix(event, timezone_name)
                lines.append(
                    f"- {event.get('title', '(untitled event)')} on "
                    f"{_format_event_when(event, timezone_name)}{weekday_suffix}"
                )
            if not person_events and not person_payload.get("error"):
                lines.append("- No events found in this range.")
    else:
        lines = [f"All named calendars ({window}):"]
        if not selected_people:
            lines.append("- No calendar people are configured.")
        for configured_person in selected_people:
            person_payload = _find_person_payload(people_payload, configured_person)
            if person_payload is None:
                lines.append(f"- {configured_person}: No events found in this range.")
                continue
            if person_payload.get("error"):
                lines.append(f"- {configured_person}: Error - {person_payload['error']}")
                continue
            person_events = _sort_events(person_payload.get("events", []))
            if not person_events:
                lines.append(f"- {configured_person}: No events found in this range.")
                continue
            for event in person_events:
                weekday_suffix = _event_weekday_suffix(event, timezone_name)
                lines.append(
                    f"- {configured_person}: {event.get('title', '(untitled event)')} on "
                    f"{_format_event_when(event, timezone_name)}{weekday_suffix}"
                )

    summary = "\n".join(lines)
    return {
        "status": "ok",
        "person_name": selected_people[0] if single_person_mode and selected_people else None,
        "people": selected_people,
        "window": window,
        "event_count": total_entries,
        "source": "google_live",
        "summary": summary,
    }


def add_calendar_event(
    title: str,
    subject: str,
    invitees: list[str],
    start_at: str,
    end_at: str | None = None,
    person_name: str | None = None,
) -> dict:
    clean_title = title.strip()
    clean_subject = subject.strip()
    clean_invitees = [email.strip() for email in invitees if email and email.strip()]

    if not clean_title:
        return {"status": "error", "message": "Missing event title."}
    if not clean_subject:
        return {"status": "error", "message": "Missing event subject."}
    if not clean_invitees:
        return {"status": "error", "message": "Missing invitees list."}
    if not start_at or not start_at.strip():
        return {"status": "error", "message": "Missing event start date/time."}

    try:
        return create_google_calendar_event(
            title=clean_title,
            subject=clean_subject,
            invitees=clean_invitees,
            start_at=start_at.strip(),
            end_at=end_at.strip() if end_at else None,
            person_name=person_name,
        )
    except Exception as exc:
        ambiguous = _parse_ambiguous_meridiem_error(str(exc))
        if ambiguous is not None:
            field_name, raw_value = ambiguous
            field_label = "start time" if field_name == "start_at" else "end time"
            return {
                "status": "needs_input",
                "message": "I can create that calendar event, but I need one quick clarification.",
                "question": f"Should `{raw_value}` be AM or PM for the {field_label}?",
                "missing_fields": [field_name],
                "pending_action": "calendar.add_calendar_event",
                "collected": {
                    "title": clean_title,
                    "subject": clean_subject,
                    "invitees": list(clean_invitees),
                    "start_at": start_at.strip(),
                    "end_at": end_at.strip() if end_at else None,
                    "person_name": person_name.strip() if person_name else None,
                },
                "ambiguous_time_field": field_name,
                "ambiguous_time_value": raw_value,
            }
        return {"status": "error", "message": _friendly_calendar_error(exc)}


def _window_days(window: str) -> int:
    return 7 if window == "weekly" else 1


def _calendar_display_timezone() -> str:
    config = load_google_permissions(settings.google_permissions_path)
    timezone_name = (config.calendar.default_timezone or "").strip()
    return timezone_name or "UTC"


def _parse_event_datetime(raw_value: str | None) -> datetime | None:
    if not raw_value:
        return None
    value = raw_value.strip()
    if not value:
        return None

    candidates = [
        value,
        value.replace("Z", "+00:00"),
    ]
    for candidate in candidates:
        try:
            dt = datetime.fromisoformat(candidate)
            if dt.tzinfo is None:
                return dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
        except ValueError:
            continue

    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(value, fmt)
            return dt.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def _parse_event_date(raw_value: str | None):
    if not raw_value:
        return None
    value = raw_value.strip()
    if not value:
        return None
    for fmt in ("%Y-%m-%d", "%d-%b-%Y", "%d-%B-%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    return None


def _resolve_calendar_people(person_name: str | None) -> list[str]:
    config = load_google_permissions(settings.google_permissions_path)
    configured_people = [binding.person_name for binding in config.calendar.people if binding.person_name]

    if person_name and person_name.strip():
        target = person_name.strip()
        target_lower = target.lower()
        for configured in configured_people:
            if configured.strip().lower() == target_lower:
                return [configured]
        return [target]

    return configured_people


def _find_person_payload(people_payload: list[dict], person_name: str) -> dict | None:
    target = person_name.strip().lower()
    for payload in people_payload:
        candidate = str(payload.get("person_name", "")).strip().lower()
        if candidate == target:
            return payload
    return None


def _sort_events(events: list[dict]) -> list[dict]:
    return sorted(
        events,
        key=lambda item: _parse_event_datetime(item.get("start_at"))
        or datetime.max.replace(tzinfo=timezone.utc),
    )


def _format_event_when(event: dict, timezone_name: str) -> str:
    raw_start = str(event.get("start_at", "")).strip()
    raw_end = str(event.get("end_at", "")).strip()

    start_date = _parse_event_date(raw_start)
    end_date = _parse_event_date(raw_end)
    if start_date:
        if end_date and end_date > start_date + timedelta(days=1):
            inclusive_end = end_date - timedelta(days=1)
            return (
                f"{start_date.strftime('%d-%b-%Y')} to {inclusive_end.strftime('%d-%b-%Y')} "
                "(all day)"
            )
        return f"{start_date.strftime('%d-%b-%Y')} (all day)"

    start_dt = _parse_event_datetime(raw_start)
    if start_dt is None:
        return raw_start or "(unknown time)"

    try:
        local_tz = ZoneInfo(timezone_name)
    except Exception:
        local_tz = timezone.utc

    start_local = start_dt.astimezone(local_tz)
    date_part = start_local.strftime("%d-%b-%Y")
    start_time = _format_time_12h(start_local)

    end_dt = _parse_event_datetime(raw_end)
    if end_dt is None:
        return f"{date_part} {start_time}"

    end_local = end_dt.astimezone(local_tz)
    end_date_part = end_local.strftime("%d-%b-%Y")
    end_time = _format_time_12h(end_local)

    if date_part == end_date_part:
        return f"{date_part} {start_time}-{end_time}"

    return f"{date_part} {start_time} to {end_date_part} {end_time}"


def _format_time_12h(value: datetime) -> str:
    hour = value.strftime("%I").lstrip("0") or "12"
    minute = value.strftime("%M")
    meridiem = value.strftime("%p").lower()
    return f"{hour}:{minute}{meridiem}"


def _friendly_calendar_error(exc: Exception) -> str:
    raw = str(exc)
    lowered = raw.lower()
    if "insufficient authentication scopes" in lowered or "insufficientpermissions" in lowered:
        return (
            "Google account is authenticated with read-only permission. "
            "Please re-authorize with calendar write scope and try again."
        )
    return raw


def _parse_ambiguous_meridiem_error(raw_message: str) -> tuple[str, str] | None:
    if not raw_message.startswith(AMBIGUOUS_MERIDIEM_PREFIX):
        return None
    payload = raw_message[len(AMBIGUOUS_MERIDIEM_PREFIX) :]
    parts = payload.split("|", 1)
    if len(parts) != 2:
        return None
    field_name = parts[0].strip()
    raw_value = parts[1].strip()
    if field_name not in {"start_at", "end_at"} or not raw_value:
        return None
    return field_name, raw_value


def _event_weekday_suffix(event: dict, timezone_name: str) -> str:
    raw_start = str(event.get("start_at", "")).strip()
    if not raw_start:
        return ""

    try:
        local_tz = ZoneInfo(timezone_name)
    except Exception:
        local_tz = timezone.utc

    start_dt = _parse_event_datetime(raw_start)
    if start_dt is not None:
        weekday = start_dt.astimezone(local_tz).strftime("%A")
        return f" ({weekday})"

    start_date = _parse_event_date(raw_start)
    if start_date is not None:
        weekday = start_date.strftime("%A")
        return f" ({weekday})"

    return ""
