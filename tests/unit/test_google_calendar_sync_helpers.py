from datetime import datetime, timezone

from app.services.google.calendar_sync import (
    _token_has_required_scopes,
    build_time_window,
    normalize_google_event,
    resolve_calendar_account_for_binding,
)
from app.services.permissions.service import (
    GoogleCalendarAccountPolicy,
    GoogleCalendarBinding,
    GooglePermissionsConfig,
)


def test_build_time_window_outputs_utc_rfc3339():
    now = datetime(2026, 3, 15, 12, 0, 0, tzinfo=timezone.utc)
    start, end = build_time_window(sync_window_days=7, now=now)
    assert start == "2026-03-15T12:00:00Z"
    assert end == "2026-03-22T12:00:00Z"


def test_normalize_google_event_datetime():
    event = {
        "summary": "County meeting",
        "start": {"dateTime": "2026-03-16T10:00:00-04:00"},
        "end": {"dateTime": "2026-03-16T11:00:00-04:00"},
        "location": "Office",
        "description": "Bring notes",
    }
    normalized = normalize_google_event(event)
    assert normalized["title"] == "County meeting"
    assert normalized["start_at"] == "2026-03-16T10:00:00-04:00"
    assert normalized["end_at"] == "2026-03-16T11:00:00-04:00"


def test_normalize_google_event_all_day():
    event = {
        "summary": "Vacation",
        "start": {"date": "2026-07-01"},
        "end": {"date": "2026-07-02"},
    }
    normalized = normalize_google_event(event)
    assert normalized["title"] == "Vacation"
    assert normalized["start_at"] == "2026-07-01"
    assert normalized["end_at"] == "2026-07-02"


def test_resolve_calendar_account_for_binding_with_account_key():
    config = GooglePermissionsConfig()
    config.calendar.accounts = [
        GoogleCalendarAccountPolicy(
            account_key="family_primary",
            account_email="family@example.com",
            enabled=True,
        )
    ]
    accounts = config.calendar.accounts
    binding = GoogleCalendarBinding(
        person_name="Natasha",
        calendar_id="natasha@example.com",
        account_key="family_primary",
    )

    account = resolve_calendar_account_for_binding(config, accounts, binding)
    assert account.account_key == "family_primary"


def test_token_has_required_scopes_true_when_subset_present():
    token_data = {
        "scopes": [
            "https://www.googleapis.com/auth/calendar.readonly",
            "https://www.googleapis.com/auth/calendar.events",
        ]
    }
    assert _token_has_required_scopes(
        token_data,
        [
            "https://www.googleapis.com/auth/calendar.readonly",
            "https://www.googleapis.com/auth/calendar.events",
        ],
    )


def test_token_has_required_scopes_false_when_missing_scope():
    token_data = {
        "scopes": [
            "https://www.googleapis.com/auth/calendar.readonly",
            "https://www.googleapis.com/auth/gmail.readonly",
        ]
    }
    assert not _token_has_required_scopes(
        token_data,
        [
            "https://www.googleapis.com/auth/calendar.readonly",
            "https://www.googleapis.com/auth/calendar.events",
        ],
    )
