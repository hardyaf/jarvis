from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from app.config import settings
from app.services.google.calendar_sync import (
    _build_calendar_service,
    _load_or_authorize_credentials,
    _load_token_store,
    _save_token_store,
    resolve_calendar_account_for_binding,
)
from app.services.permissions.service import (
    find_google_calendar_binding,
    list_calendar_accounts,
    load_google_permissions,
    required_google_scopes,
)


CALENDAR_WRITE_SCOPE = "https://www.googleapis.com/auth/calendar.events"
AMBIGUOUS_MERIDIEM_PREFIX = "AMBIGUOUS_MERIDIEM|"


class AmbiguousMeridiemError(Exception):
    pass


def create_google_calendar_event(
    title: str,
    subject: str,
    invitees: list[str],
    start_at: str,
    end_at: str | None = None,
    person_name: str | None = None,
) -> dict[str, Any]:
    config = load_google_permissions(settings.google_permissions_path)
    accounts = list_calendar_accounts(config)
    if not accounts:
        raise RuntimeError("No enabled calendar accounts configured.")
    if not config.calendar.people:
        raise RuntimeError("No person bindings configured under calendar.people.")

    token_store_path = Path(config.oauth.token_store_path)
    token_store = _load_token_store(token_store_path)

    binding = _resolve_target_binding(config, person_name, token_store)
    account = resolve_calendar_account_for_binding(config, accounts, binding)

    scopes = required_google_scopes(config)
    if CALENDAR_WRITE_SCOPE not in scopes:
        scopes.append(CALENDAR_WRITE_SCOPE)

    resolved_invitees, unresolved_invitees = _resolve_invitee_emails(
        invitees=invitees,
        config=config,
        accounts=accounts,
    )
    if unresolved_invitees:
        known_people = ", ".join(binding.person_name for binding in config.calendar.people)
        raise RuntimeError(
            "Unknown invitee name(s): "
            + ", ".join(unresolved_invitees)
            + ". Use email addresses or configured names: "
            + (known_people or "(none configured)")
            + "."
        )

    event_body = _build_event_body(
        title=title,
        subject=subject,
        invitees=resolved_invitees,
        start_at=start_at,
        end_at=end_at,
        timezone_name=config.calendar.default_timezone,
    )

    creds, token_store, changed = _load_or_authorize_credentials(
        config=config,
        account_key=account.account_key,
        scopes=scopes,
        token_store=token_store,
    )
    if changed:
        _save_token_store(token_store_path, token_store)
    service = _build_calendar_service(creds)
    created = (
        service.events()
        .insert(
            calendarId=binding.calendar_id,
            body=event_body,
            sendUpdates="all",
        )
        .execute()
    )

    start = created.get("start", {}) or {}
    end = created.get("end", {}) or {}

    return {
        "status": "created",
        "person_name": binding.person_name,
        "account_key": account.account_key,
        "calendar_id": binding.calendar_id,
        "google_event_id": created.get("id"),
        "title": created.get("summary", title),
        "subject": created.get("description", subject),
        "invitees": [att.get("email") for att in (created.get("attendees") or []) if att.get("email")],
        "start_at": start.get("dateTime") or start.get("date"),
        "end_at": end.get("dateTime") or end.get("date"),
    }


def _resolve_target_binding(config, person_name: str | None, token_store: dict[str, Any]):
    if person_name:
        binding = find_google_calendar_binding(config, person_name)
        if binding is None:
            raise RuntimeError(f"No calendar binding found for person '{person_name}'.")
        return binding

    # If no person was specified, prefer a person whose account already has a token.
    token_keys = {str(k).strip().lower() for k in token_store.keys()}
    for binding in config.calendar.people:
        if binding.account_key and binding.account_key.strip().lower() in token_keys:
            return binding

    # Otherwise default to the first configured person.
    return config.calendar.people[0]


def _build_event_body(
    title: str,
    subject: str,
    invitees: list[str],
    start_at: str,
    end_at: str | None,
    timezone_name: str,
) -> dict[str, Any]:
    try:
        start_dt = _parse_user_datetime(start_at, timezone_name)
    except AmbiguousMeridiemError as exc:
        raise RuntimeError(
            f"{AMBIGUOUS_MERIDIEM_PREFIX}start_at|{start_at.strip()}"
        ) from exc
    if start_dt is None:
        raise RuntimeError(
            "Invalid start date/time. Use '2026-03-20 14:30', '2026-03-17 7pm', "
            "'20-Mar-2026 7:30pm', 'tomorrow at 6', 'this week wednesday at 6pm', "
            "or ISO '2026-03-20T14:30:00-04:00'."
        )

    if end_at:
        end_dt = _parse_end_datetime(
            raw_end_at=end_at,
            start_dt=start_dt,
            timezone_name=timezone_name,
        )
    else:
        end_dt = None
    if end_at and end_dt is None:
        raise RuntimeError(
            "Invalid end date/time. Use duration like '1 hour' or '90 minutes', "
            "an end time like '7pm', or full date/time like '2026-03-20 15:30', "
            "or ISO '2026-03-20T15:30:00-04:00'."
        )
    if end_dt is None:
        end_dt = start_dt + timedelta(hours=1)
    if end_dt <= start_dt:
        raise RuntimeError("End date/time must be after start date/time.")

    attendees = [{"email": email} for email in invitees]
    return {
        "summary": title,
        "description": subject,
        "attendees": attendees,
        "start": {
            "dateTime": start_dt.isoformat().replace("+00:00", "Z"),
            "timeZone": timezone_name,
        },
        "end": {
            "dateTime": end_dt.isoformat().replace("+00:00", "Z"),
            "timeZone": timezone_name,
        },
    }


def _parse_end_datetime(
    raw_end_at: str,
    start_dt: datetime,
    timezone_name: str,
) -> datetime | None:
    value = raw_end_at.strip()
    if not value:
        return None

    try:
        parsed = _parse_user_datetime(value, timezone_name)
    except AmbiguousMeridiemError as exc:
        raise RuntimeError(
            f"{AMBIGUOUS_MERIDIEM_PREFIX}end_at|{value}"
        ) from exc
    if parsed is not None:
        return parsed

    duration = _parse_duration_text(value)
    if duration is not None:
        return start_dt + duration

    try:
        time_only = _parse_time_only_end_datetime(
            raw_value=value,
            start_dt=start_dt,
            timezone_name=timezone_name,
        )
    except AmbiguousMeridiemError as exc:
        raise RuntimeError(
            f"{AMBIGUOUS_MERIDIEM_PREFIX}end_at|{value}"
        ) from exc
    if time_only is not None:
        return time_only

    return None


def _resolve_invitee_emails(
    invitees: list[str],
    config,
    accounts,
) -> tuple[list[str], list[str]]:
    alias_to_email = _build_invitee_alias_map(config=config, accounts=accounts)

    resolved: list[str] = []
    unresolved: list[str] = []
    seen_emails: set[str] = set()

    for raw in invitees:
        text = str(raw or "").strip()
        if not text:
            continue

        if _looks_like_email(text):
            normalized_email = text.lower()
            if normalized_email not in seen_emails:
                seen_emails.add(normalized_email)
                resolved.append(normalized_email)
            continue

        alias = _normalize_invitee_alias(text)
        target_email = alias_to_email.get(alias.lower())
        if not target_email:
            unresolved.append(text)
            continue

        normalized_email = target_email.lower()
        if normalized_email not in seen_emails:
            seen_emails.add(normalized_email)
            resolved.append(normalized_email)

    return resolved, unresolved


def _build_invitee_alias_map(config, accounts) -> dict[str, str]:
    alias_map: dict[str, str] = {}
    account_by_key = {account.account_key.strip().lower(): account for account in accounts}

    for binding in config.calendar.people:
        person_name = binding.person_name.strip()
        if not person_name:
            continue

        email = _binding_email(binding=binding, account_by_key=account_by_key)
        if not email:
            continue

        aliases = {
            person_name,
            f"{person_name} calendar",
            f"{person_name} calandar",
        }
        for alias in aliases:
            normalized = _normalize_invitee_alias(alias)
            if normalized:
                alias_map[normalized.lower()] = email

    for account in accounts:
        if not account.account_email:
            continue
        key_alias = account.account_key.strip()
        if key_alias:
            alias_map[_normalize_invitee_alias(key_alias).lower()] = account.account_email

    return alias_map


def _binding_email(binding, account_by_key: dict[str, Any]) -> str | None:
    if binding.account_email and _looks_like_email(binding.account_email):
        return binding.account_email
    if binding.calendar_id and _looks_like_email(binding.calendar_id):
        return binding.calendar_id
    if binding.account_key:
        account = account_by_key.get(binding.account_key.strip().lower())
        if account and account.account_email and _looks_like_email(account.account_email):
            return account.account_email
    return None


def _normalize_invitee_alias(raw_value: str) -> str:
    normalized = re.sub(r"\s+", " ", raw_value.strip())
    normalized = re.sub(r"(?i)\s+cal(?:e|a)ndar$", "", normalized).strip()
    normalized = re.sub(r"[.,!?;:]+$", "", normalized)
    normalized = re.sub(r"(?i)\s*['’]s$", "", normalized)
    normalized = re.sub(r"['’]+$", "", normalized)
    return normalized


def _looks_like_email(value: str) -> bool:
    return bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", value.strip()))


def _parse_user_datetime(raw_value: str | None, timezone_name: str) -> datetime | None:
    if raw_value is None:
        return None
    value = raw_value.strip()
    if not value:
        return None
    try:
        local_tz = ZoneInfo(timezone_name)
    except Exception:
        local_tz = timezone.utc

    normalized = _normalize_datetime_text(value)

    candidates = [
        normalized,
        normalized.replace("Z", "+00:00"),
        normalized.replace(" ", "T"),
        normalized.replace(" ", "T").replace("Z", "+00:00"),
    ]
    for candidate in candidates:
        try:
            parsed = datetime.fromisoformat(candidate)
            if parsed.tzinfo is None:
                return parsed.replace(tzinfo=local_tz).astimezone(timezone.utc)
            return parsed.astimezone(timezone.utc)
        except ValueError:
            continue

    for fmt in (
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d %H",
        "%Y-%m-%d %I:%M %p",
        "%Y-%m-%d %I %p",
        "%d-%b-%Y %H:%M",
        "%d-%b-%Y %I:%M %p",
        "%d-%b-%Y %I %p",
        "%d-%B-%Y %H:%M",
        "%d-%B-%Y %I:%M %p",
        "%d-%B-%Y %I %p",
        "%Y-%m-%d",
        "%d-%b-%Y",
        "%d-%B-%Y",
    ):
        try:
            parsed = datetime.strptime(normalized, fmt).replace(tzinfo=local_tz)
            return parsed.astimezone(timezone.utc)
        except ValueError:
            continue

    natural = _normalize_natural_datetime_text(normalized)
    natural_formats = (
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d %I:%M %p",
        "%Y-%m-%d %I %p",
        "%B %d %Y %H:%M",
        "%B %d %Y %I:%M %p",
        "%B %d %Y %I %p",
        "%b %d %Y %H:%M",
        "%b %d %Y %I:%M %p",
        "%b %d %Y %I %p",
        "%B %d %H:%M",
        "%B %d %I:%M %p",
        "%B %d %I %p",
        "%b %d %H:%M",
        "%b %d %I:%M %p",
        "%b %d %I %p",
    )
    for fmt in natural_formats:
        try:
            parsed = datetime.strptime(natural, fmt)
            if "%Y" not in fmt:
                parsed = parsed.replace(year=datetime.now(local_tz).year)
            parsed = parsed.replace(tzinfo=local_tz)
            return parsed.astimezone(timezone.utc)
        except ValueError:
            continue

    relative = _parse_relative_datetime(normalized, local_tz)
    if relative is not None:
        return relative.astimezone(timezone.utc)

    return None


def _normalize_datetime_text(raw_value: str) -> str:
    normalized = re.sub(r"\s+", " ", raw_value.strip())
    normalized = re.sub(
        r"(?i)\b([ap])\s*\.?\s*m\.?\b",
        lambda match: "AM" if match.group(1).lower() == "a" else "PM",
        normalized,
    )
    normalized = re.sub(r"(?i)\b(a\.?m\.?)\b", "AM", normalized)
    normalized = re.sub(r"(?i)\b(p\.?m\.?)\b", "PM", normalized)
    normalized = re.sub(r"(?i)(\d)(AM|PM)\b", r"\1 \2", normalized)
    normalized = _normalize_relative_day_typos(normalized)
    return normalized


def _normalize_natural_datetime_text(raw_value: str) -> str:
    normalized = re.sub(
        r"(?i)^(monday|tuesday|wednesday|thursday|friday|saturday|sunday),?\s+",
        "",
        raw_value.strip(),
    )
    normalized = re.sub(r"(?i)\bat\b", " ", normalized)
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return normalized


def _parse_relative_datetime(raw_value: str, local_tz) -> datetime | None:
    text = re.sub(r"\s+", " ", raw_value.strip().lower())
    text = re.sub(r"^(on|for)\s+", "", text)
    text = re.sub(r"(?i)\bat\b", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return None

    now_local = datetime.now(local_tz)
    today = now_local.date()

    # today/tomorrow/yesterday [time]
    relative_day = re.match(r"^(today|tomorrow|yesterday)(?:\s+(.+))?$", text)
    if relative_day:
        day_word = relative_day.group(1)
        time_text = (relative_day.group(2) or "").strip()
        day_offset = {"yesterday": -1, "today": 0, "tomorrow": 1}[day_word]
        target_date = today + timedelta(days=day_offset)
        return _compose_local_datetime(target_date, time_text, local_tz)

    # this/next week weekday [time], this/next weekday [time], bare weekday [time]
    weekdays = {
        "monday": 0,
        "tuesday": 1,
        "wednesday": 2,
        "thursday": 3,
        "friday": 4,
        "saturday": 5,
        "sunday": 6,
    }
    weekday_match = re.match(
        r"^(?:(this|next|coming)\s+)?(?:week\s+)?"
        r"(monday|tuesday|wednesday|thursday|friday|saturday|sunday)"
        r"(?:\s+(.+))?$",
        text,
    )
    if weekday_match:
        qualifier = (weekday_match.group(1) or "").strip()
        weekday_name = weekday_match.group(2)
        time_text = (weekday_match.group(3) or "").strip()
        target_weekday = weekdays[weekday_name]
        target_date = _resolve_weekday_date(today, target_weekday, qualifier)
        return _compose_local_datetime(target_date, time_text, local_tz)

    return None


def _resolve_weekday_date(base_date, target_weekday: int, qualifier: str):
    today_weekday = base_date.weekday()
    days_ahead = (target_weekday - today_weekday) % 7
    if qualifier in {"next", "coming"}:
        if days_ahead == 0:
            days_ahead = 7
    # Bare weekday and "this <weekday>" resolve to the next occurrence, including today.
    return base_date + timedelta(days=days_ahead)


def _compose_local_datetime(target_date, time_text: str, local_tz) -> datetime | None:
    if not time_text:
        hour, minute = 0, 0
    else:
        parsed_time = _parse_time_text(time_text)
        if parsed_time is None:
            return None
        hour, minute = parsed_time
    return datetime(
        target_date.year,
        target_date.month,
        target_date.day,
        hour,
        minute,
        tzinfo=local_tz,
    )


def _parse_time_text(raw_time: str) -> tuple[int, int] | None:
    value = re.sub(r"\s+", " ", raw_time.strip().lower())
    if not value:
        return 0, 0

    value = re.sub(r"(?i)\bo'?clock\b", "", value).strip()
    value = re.sub(r"[.,]$", "", value).strip()
    if value in {"noon"}:
        return 12, 0
    if value in {"midnight"}:
        return 0, 0

    # 24-hour style: 18, 18:30
    m24 = re.match(r"^(\d{1,2})(?::(\d{2}))?$", value)
    if m24:
        hour = int(m24.group(1))
        minute = int(m24.group(2) or "0")
        if 1 <= hour <= 12:
            raise AmbiguousMeridiemError(f"Ambiguous time '{raw_time}' (AM/PM missing).")
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            return hour, minute
        return None

    # 12-hour style: 6pm, 6:30 pm, 12am, 12:15am
    m12 = re.match(r"^(\d{1,2})(?::(\d{2}))?\s*(am|pm)$", value)
    if m12:
        hour = int(m12.group(1))
        minute = int(m12.group(2) or "0")
        ampm = m12.group(3)
        if not (1 <= hour <= 12 and 0 <= minute <= 59):
            return None
        if hour == 12:
            hour = 0
        if ampm == "pm":
            hour += 12
        return hour, minute

    return None


def _parse_duration_text(raw_value: str) -> timedelta | None:
    text = re.sub(r"\s+", " ", raw_value.strip().lower())
    text = re.sub(r"^[,;:\-]+", "", text).strip()
    text = re.sub(r"^(for|duration|length|lasts?|about|around|in)\s+", "", text).strip()
    text = re.sub(r"[.,]$", "", text).strip()
    if not text:
        return None

    if text in {"an hour", "a hour", "one hour"}:
        return timedelta(hours=1)
    if text in {"half hour", "half an hour"}:
        return timedelta(minutes=30)
    if text in {"quarter hour"}:
        return timedelta(minutes=15)

    total_minutes = 0.0
    matched_any = False
    for match in re.finditer(
        r"(\d+(?:\.\d+)?)\s*(hours?|hrs?|hr|h|minutes?|mins?|min|m)\b",
        text,
    ):
        matched_any = True
        amount = float(match.group(1))
        unit = match.group(2)
        if unit.startswith(("hour", "hr", "h")):
            total_minutes += amount * 60
        else:
            total_minutes += amount

    if not matched_any or total_minutes <= 0:
        return None
    return timedelta(minutes=total_minutes)


def _parse_time_only_end_datetime(
    raw_value: str,
    start_dt: datetime,
    timezone_name: str,
) -> datetime | None:
    text = re.sub(r"\s+", " ", raw_value.strip())
    text = re.sub(
        r"(?i)^(?:to|until|by|end(?:\s+time)?(?:\s+at)?|ends?\s+at|for)\s+",
        "",
        text,
    ).strip()
    if not text:
        return None

    try:
        local_tz = ZoneInfo(timezone_name)
    except Exception:
        local_tz = timezone.utc

    start_local = start_dt.astimezone(local_tz)
    parsed_time = _parse_time_text(text)
    if parsed_time is None:
        return None

    hour, minute = parsed_time
    end_local = start_local.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if end_local <= start_local:
        end_local = end_local + timedelta(days=1)
    return end_local.astimezone(timezone.utc)


def _normalize_relative_day_typos(raw_value: str) -> str:
    normalized = raw_value
    # Common "tomorrow" misspellings from chat/voice-to-text inputs.
    normalized = re.sub(r"(?i)\btom{1,2}o?r{1,2}ow\b", "tomorrow", normalized)
    normalized = re.sub(r"(?i)\btmrw\b", "tomorrow", normalized)
    return normalized
