from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from app.config import settings
from app.services.permissions.service import (
    GoogleCalendarAccountPolicy,
    GoogleCalendarBinding,
    GooglePermissionsConfig,
    find_google_calendar_account,
    list_calendar_accounts,
    load_google_permissions,
    required_google_scopes,
)


CALENDAR_READ_SCOPE = "https://www.googleapis.com/auth/calendar.readonly"


def build_time_window(sync_window_days: int, now: datetime | None = None) -> tuple[str, str]:
    if now is None:
        now = datetime.now(timezone.utc)

    start = now.astimezone(timezone.utc)
    end = (now + timedelta(days=sync_window_days)).astimezone(timezone.utc)
    return _to_rfc3339(start), _to_rfc3339(end)


def normalize_google_event(event: dict[str, Any]) -> dict[str, str | None]:
    start = event.get("start", {}) or {}
    end = event.get("end", {}) or {}

    start_at = _clean_string(start.get("dateTime") or start.get("date"))
    end_at = _clean_string(end.get("dateTime") or end.get("date"))

    if not start_at:
        raise ValueError("Google event missing start date/dateTime")

    title = _clean_string(event.get("summary")) or "(untitled event)"
    location = _clean_string(event.get("location"))
    description = _clean_string(event.get("description"))

    return {
        "title": title,
        "start_at": start_at,
        "end_at": end_at,
        "location": location,
        "description": description,
    }


def read_google_calendar_events(
    person_names: list[str] | None = None,
    window_days: int | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    config = load_google_permissions(settings.google_permissions_path)
    accounts = list_calendar_accounts(config)

    if not accounts:
        raise RuntimeError(
            "No enabled Google Calendar accounts configured in permissions/google_permissions.yaml."
        )

    if not config.calendar.people:
        raise RuntimeError("No calendar people bindings configured in permissions/google_permissions.yaml.")

    configured_by_name = {
        binding.person_name.strip().lower(): binding for binding in config.calendar.people
    }
    selected_bindings: list[GoogleCalendarBinding] = []
    missing_people: list[str] = []
    seen_people: set[str] = set()

    if person_names:
        for raw_name in person_names:
            name = raw_name.strip()
            if not name:
                continue
            key = name.lower()
            if key in seen_people:
                continue
            seen_people.add(key)
            binding = configured_by_name.get(key)
            if binding is None:
                missing_people.append(name)
            else:
                selected_bindings.append(binding)
    else:
        selected_bindings = list(config.calendar.people)

    if not selected_bindings and not missing_people:
        return {"status": "no_bindings", "people": [], "event_count": 0}

    scopes = required_google_scopes(config)
    if CALENDAR_READ_SCOPE not in scopes:
        scopes.append(CALENDAR_READ_SCOPE)

    effective_window_days = window_days or config.calendar.sync_window_days
    time_min, time_max = build_time_window(effective_window_days, now=now)

    token_store_path = Path(config.oauth.token_store_path)
    token_store = _load_token_store(token_store_path)
    credentials_by_account: dict[str, Any] = {}
    calendar_services: dict[str, Any] = {}
    token_store_changed = False

    people_payload: list[dict[str, Any]] = []
    event_count = 0

    for binding in selected_bindings:
        person_payload = {
            "person_name": binding.person_name,
            "calendar_id": binding.calendar_id,
            "account_key": None,
            "events": [],
            "error": None,
        }
        try:
            account = resolve_calendar_account_for_binding(config, accounts, binding)
            account_key = account.account_key
            person_payload["account_key"] = account_key

            if account_key not in credentials_by_account:
                creds, token_store, changed = _load_or_authorize_credentials(
                    config=config,
                    account_key=account_key,
                    scopes=scopes,
                    token_store=token_store,
                )
                credentials_by_account[account_key] = creds
                token_store_changed = token_store_changed or changed

            if account_key not in calendar_services:
                calendar_services[account_key] = _build_calendar_service(credentials_by_account[account_key])

            raw_events = _fetch_google_calendar_events(
                service=calendar_services[account_key],
                calendar_id=binding.calendar_id,
                time_min=time_min,
                time_max=time_max,
                timezone_name=config.calendar.default_timezone,
            )
            normalized_events = [normalize_google_event(event) for event in raw_events]
            person_payload["events"] = normalized_events
            event_count += len(normalized_events)
        except Exception as exc:
            person_payload["error"] = str(exc)

        people_payload.append(person_payload)

    for missing_name in missing_people:
        people_payload.append(
            {
                "person_name": missing_name,
                "calendar_id": None,
                "account_key": None,
                "events": [],
                "error": f"No calendar binding configured for '{missing_name}'.",
            }
        )

    if token_store_changed:
        _save_token_store(token_store_path, token_store)

    return {
        "status": "ok",
        "time_min": time_min,
        "time_max": time_max,
        "window_days": effective_window_days,
        "people": people_payload,
        "event_count": event_count,
    }


def sync_google_calendar_events(
    dry_run: bool = False,
    person_names: list[str] | None = None,
) -> dict[str, Any]:
    # Legacy compatibility wrapper.
    result = read_google_calendar_events(person_names=person_names)
    return {
        "status": result.get("status", "ok"),
        "dry_run": True,
        "time_min": result.get("time_min"),
        "time_max": result.get("time_max"),
        "synced_people": [
            {
                "person_name": person.get("person_name"),
                "calendar_id": person.get("calendar_id"),
                "account_key": person.get("account_key"),
                "events": len(person.get("events", [])),
                "written": 0,
                "error": person.get("error"),
            }
            for person in result.get("people", [])
        ],
        "events_written": 0,
    }


def resolve_calendar_account_for_binding(
    config: GooglePermissionsConfig,
    accounts: list[GoogleCalendarAccountPolicy],
    binding: GoogleCalendarBinding,
) -> GoogleCalendarAccountPolicy:
    if binding.account_key:
        account = find_google_calendar_account(config, binding.account_key)
        if account is None:
            raise RuntimeError(
                f"No calendar account found for binding '{binding.person_name}' "
                f"with account_key='{binding.account_key}'."
            )
        return account

    if binding.account_email:
        target_email = binding.account_email.strip().lower()
        for account in accounts:
            if account.account_email.strip().lower() == target_email:
                return account
        raise RuntimeError(
            f"No calendar account found for binding '{binding.person_name}' "
            f"with account_email='{binding.account_email}'."
        )

    if len(accounts) == 1:
        return accounts[0]

    raise RuntimeError(
        f"Binding '{binding.person_name}' is ambiguous. Set account_key or account_email "
        "because multiple calendar accounts are enabled."
    )


def _clean_string(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _to_rfc3339(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _load_token_store(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    raw = path.read_text(encoding="utf-8").strip()
    if not raw:
        return {}
    loaded = json.loads(raw)
    if not isinstance(loaded, dict):
        raise ValueError(f"Google token store must be a JSON object: {path}")
    return loaded


def _save_token_store(path: Path, token_store: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(token_store, indent=2), encoding="utf-8")


def _load_or_authorize_credentials(
    config: GooglePermissionsConfig,
    account_key: str,
    scopes: list[str],
    token_store: dict[str, Any],
) -> tuple[Any, dict[str, Any], bool]:
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow

    token_data = token_store.get(account_key)
    creds = None

    if isinstance(token_data, dict) and _token_has_required_scopes(token_data, scopes):
        creds = Credentials.from_authorized_user_info(token_data, scopes=scopes)

    if creds and not creds.has_scopes(scopes):
        creds = None

    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())

    if not creds or not creds.valid:
        client_config = _resolve_client_config(config)

        flow = InstalledAppFlow.from_client_config(client_config, scopes=scopes)
        flow.redirect_uri = config.oauth.redirect_uri
        creds = flow.run_local_server(
            port=0,
            access_type="offline",
            prompt="consent",
            include_granted_scopes="true",
        )

    token_store[account_key] = json.loads(creds.to_json())
    return creds, token_store, True


def _token_has_required_scopes(token_data: dict[str, Any], required_scopes: list[str]) -> bool:
    raw_scopes = token_data.get("scopes")
    if not isinstance(raw_scopes, list):
        return False

    token_scopes = {str(scope).strip() for scope in raw_scopes if str(scope).strip()}
    required = {str(scope).strip() for scope in required_scopes if str(scope).strip()}
    return required.issubset(token_scopes)


def _build_calendar_service(credentials: Any):
    from googleapiclient.discovery import build

    return build("calendar", "v3", credentials=credentials, cache_discovery=False)


def _resolve_client_config(config: GooglePermissionsConfig) -> dict[str, Any]:
    if config.oauth.client_id and config.oauth.client_secret:
        return {
            "installed": {
                "client_id": config.oauth.client_id,
                "client_secret": config.oauth.client_secret,
                "project_id": config.oauth.project_id or "",
                "auth_uri": config.oauth.auth_uri,
                "token_uri": config.oauth.token_uri,
                "redirect_uris": [config.oauth.redirect_uri],
            }
        }

    credentials_file = config.oauth.client_credentials_file
    if credentials_file:
        path = Path(credentials_file)
        if not path.exists():
            raise RuntimeError(f"Google OAuth credentials file not found: {credentials_file}")

        loaded = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(loaded, dict):
            raise RuntimeError("Google OAuth credentials file must be a JSON object.")

        if "installed" in loaded and isinstance(loaded["installed"], dict):
            return {"installed": loaded["installed"]}
        if "web" in loaded and isinstance(loaded["web"], dict):
            return {"web": loaded["web"]}

        raise RuntimeError(
            "Google OAuth credentials JSON must contain either 'installed' or 'web' root object."
        )

    raise RuntimeError(
        "Google OAuth client_id/client_secret are missing and no oauth.client_credentials_file is set."
    )


def _fetch_google_calendar_events(
    service: Any,
    calendar_id: str,
    time_min: str,
    time_max: str,
    timezone_name: str,
) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    page_token = None

    while True:
        response = (
            service.events()
            .list(
                calendarId=calendar_id,
                timeMin=time_min,
                timeMax=time_max,
                singleEvents=True,
                orderBy="startTime",
                maxResults=2500,
                pageToken=page_token,
                timeZone=timezone_name,
            )
            .execute()
        )
        events.extend(response.get("items", []))
        page_token = response.get("nextPageToken")
        if not page_token:
            break

    return events
