import pytest
import app.services.google.calendar_events as calendar_events_module
from app.services.google.calendar_events import (
    create_google_calendar_event,
    _build_event_body,
    _parse_user_datetime,
    _resolve_invitee_emails,
)
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from app.services.permissions.service import (
    GoogleCalendarAccountPolicy,
    GoogleCalendarBinding,
    GooglePermissionsConfig,
)


def test_parse_user_datetime_accepts_simple_format():
    parsed = _parse_user_datetime("2026-03-20 14:00", "America/New_York")
    assert parsed is not None
    assert parsed.year == 2026
    assert parsed.month == 3
    assert parsed.day == 20
    assert parsed.hour == 18
    assert parsed.minute == 0


def test_parse_user_datetime_accepts_ampm_format():
    parsed = _parse_user_datetime("2026-03-17 7pm", "America/New_York")
    assert parsed is not None
    assert parsed.year == 2026
    assert parsed.month == 3
    assert parsed.day == 17
    assert parsed.hour == 23
    assert parsed.minute == 0


def test_parse_user_datetime_accepts_human_readable_format():
    parsed = _parse_user_datetime("20-Mar-2026 7:30pm", "America/New_York")
    assert parsed is not None
    assert parsed.year == 2026
    assert parsed.month == 3
    assert parsed.day == 20
    assert parsed.hour == 23
    assert parsed.minute == 30


def test_parse_user_datetime_accepts_weekday_month_day_format():
    parsed = _parse_user_datetime("Monday March 16 at 6:30pm", "America/New_York")
    assert parsed is not None
    assert parsed.year == 2026
    assert parsed.month == 3
    assert parsed.day == 16
    assert parsed.hour == 22
    assert parsed.minute == 30


def test_parse_user_datetime_accepts_iso_with_at_keyword():
    parsed = _parse_user_datetime("2026-03-16 at 6pm", "America/New_York")
    assert parsed is not None
    assert parsed.year == 2026
    assert parsed.month == 3
    assert parsed.day == 16
    assert parsed.hour == 22
    assert parsed.minute == 0


def test_parse_user_datetime_accepts_spaced_meridiem():
    parsed = _parse_user_datetime("This Tuesday at 6:00 p m", "America/New_York")
    assert parsed is not None
    assert parsed.hour == 22
    assert parsed.minute == 0


def test_parse_user_datetime_accepts_relative_tomorrow_with_meridiem():
    tz_name = "America/New_York"
    tz = ZoneInfo(tz_name)
    parsed = _parse_user_datetime("tomorrow at 6pm", tz_name)
    assert parsed is not None

    parsed_local = parsed.astimezone(tz)
    expected_date = (datetime.now(tz) + timedelta(days=1)).date()
    assert parsed_local.date() == expected_date
    assert parsed_local.hour == 18
    assert parsed_local.minute == 0


def test_parse_user_datetime_accepts_this_week_weekday():
    tz_name = "America/New_York"
    tz = ZoneInfo(tz_name)
    parsed = _parse_user_datetime("this week wednesday at 6pm", tz_name)
    assert parsed is not None

    parsed_local = parsed.astimezone(tz)
    now_local = datetime.now(tz)
    day_delta = (parsed_local.date() - now_local.date()).days

    assert parsed_local.weekday() == 2
    assert 0 <= day_delta <= 7
    assert parsed_local.hour == 18
    assert parsed_local.minute == 0


def test_build_event_body_with_explicit_start_end():
    body = _build_event_body(
        title="Sprint Sync",
        subject="Weekly update",
        invitees=["a@x.com", "b@y.com"],
        start_at="2026-03-20 14:00",
        end_at="2026-03-20 15:00",
        timezone_name="America/New_York",
    )
    assert body["summary"] == "Sprint Sync"
    assert body["description"] == "Weekly update"
    assert len(body["attendees"]) == 2
    assert body["start"]["dateTime"] == "2026-03-20T18:00:00Z"
    assert body["end"]["dateTime"] == "2026-03-20T19:00:00Z"


def test_build_event_body_defaults_to_one_hour_duration():
    body = _build_event_body(
        title="Sprint Sync",
        subject="Weekly update",
        invitees=["a@x.com"],
        start_at="2026-03-20 14:00",
        end_at=None,
        timezone_name="America/New_York",
    )
    assert body["start"]["dateTime"] == "2026-03-20T18:00:00Z"
    assert body["end"]["dateTime"] == "2026-03-20T19:00:00Z"


def test_build_event_body_accepts_duration_end_text():
    body = _build_event_body(
        title="Sprint Sync",
        subject="Weekly update",
        invitees=["a@x.com"],
        start_at="2026-03-20 14:00",
        end_at="90 minutes",
        timezone_name="America/New_York",
    )
    assert body["start"]["dateTime"] == "2026-03-20T18:00:00Z"
    assert body["end"]["dateTime"] == "2026-03-20T19:30:00Z"


def test_build_event_body_accepts_time_only_end_text():
    body = _build_event_body(
        title="Sprint Sync",
        subject="Weekly update",
        invitees=["a@x.com"],
        start_at="2026-03-20 14:00",
        end_at="7pm",
        timezone_name="America/New_York",
    )
    assert body["start"]["dateTime"] == "2026-03-20T18:00:00Z"
    assert body["end"]["dateTime"] == "2026-03-20T23:00:00Z"


def test_build_event_body_flags_ambiguous_relative_time():
    with pytest.raises(RuntimeError, match=r"^AMBIGUOUS_MERIDIEM\|start_at\|tomorrow at 6$"):
        _build_event_body(
            title="Sprint Sync",
            subject="Weekly update",
            invitees=["a@x.com"],
            start_at="tomorrow at 6",
            end_at=None,
            timezone_name="America/New_York",
        )


def test_create_google_calendar_event_ambiguous_time_skips_auth(monkeypatch):
    config = GooglePermissionsConfig()
    config.oauth.token_store_path = "data/test_google_tokens.json"
    config.calendar.default_timezone = "America/New_York"
    config.calendar.people = [
        GoogleCalendarBinding(
            person_name="Alex",
            calendar_id="hardyaf@gmail.com",
            account_key="alex",
        )
    ]
    config.calendar.accounts = [
        GoogleCalendarAccountPolicy(
            account_key="alex",
            account_email="hardyaf@gmail.com",
            enabled=True,
        )
    ]

    monkeypatch.setattr(calendar_events_module, "load_google_permissions", lambda path: config)
    monkeypatch.setattr(calendar_events_module, "_load_token_store", lambda path: {})

    auth_called = {"value": False}

    def fake_authorize(*args, **kwargs):
        auth_called["value"] = True
        raise AssertionError("OAuth should not run for ambiguous local datetime input.")

    monkeypatch.setattr(calendar_events_module, "_load_or_authorize_credentials", fake_authorize)

    with pytest.raises(RuntimeError, match=r"^AMBIGUOUS_MERIDIEM\|start_at\|tomorrow at 6$"):
        create_google_calendar_event(
            title="Team Sync",
            subject="Weekly update",
            invitees=["Alex"],
            start_at="tomorrow at 6",
            person_name="Alex",
        )

    assert auth_called["value"] is False


def test_create_google_calendar_event_saves_token_before_insert(monkeypatch):
    config = GooglePermissionsConfig()
    config.oauth.token_store_path = "data/test_google_tokens.json"
    config.calendar.default_timezone = "America/New_York"
    config.calendar.people = [
        GoogleCalendarBinding(
            person_name="Alex",
            calendar_id="hardyaf@gmail.com",
            account_key="alex",
        )
    ]
    config.calendar.accounts = [
        GoogleCalendarAccountPolicy(
            account_key="alex",
            account_email="hardyaf@gmail.com",
            enabled=True,
        )
    ]

    monkeypatch.setattr(calendar_events_module, "load_google_permissions", lambda path: config)
    monkeypatch.setattr(calendar_events_module, "_load_token_store", lambda path: {})

    token_saved = {"value": False}

    def fake_save_token_store(path, token_store):
        token_saved["value"] = True

    monkeypatch.setattr(calendar_events_module, "_save_token_store", fake_save_token_store)
    monkeypatch.setattr(
        calendar_events_module,
        "_load_or_authorize_credentials",
        lambda **kwargs: (object(), {"alex": {"scopes": []}}, True),
    )

    class _FakeEvents:
        def insert(self, **kwargs):
            raise RuntimeError("insert failed after auth")

    class _FakeService:
        def events(self):
            return _FakeEvents()

    monkeypatch.setattr(calendar_events_module, "_build_calendar_service", lambda creds: _FakeService())

    with pytest.raises(RuntimeError, match="insert failed after auth"):
        create_google_calendar_event(
            title="Team Sync",
            subject="Weekly update",
            invitees=["Alex"],
            start_at="2026-03-20 6pm",
            person_name="Alex",
        )

    assert token_saved["value"] is True


def test_resolve_invitee_emails_accepts_named_people():
    config = GooglePermissionsConfig()
    config.calendar.people = [
        GoogleCalendarBinding(
            person_name="Alex",
            calendar_id="hardyaf@gmail.com",
            account_key="alex",
        ),
        GoogleCalendarBinding(
            person_name="Natasha",
            calendar_id="terpstra.nj@gmail.com",
            account_key="natasha",
        ),
    ]
    accounts = [
        GoogleCalendarAccountPolicy(account_key="alex", account_email="hardyaf@gmail.com"),
        GoogleCalendarAccountPolicy(account_key="natasha", account_email="terpstra.nj@gmail.com"),
    ]

    resolved, unresolved = _resolve_invitee_emails(
        invitees=["Alex", "Natasha calendar", "hardyaf@gmail.com", "Natasha calandar"],
        config=config,
        accounts=accounts,
    )

    assert unresolved == []
    assert resolved == ["hardyaf@gmail.com", "terpstra.nj@gmail.com"]


def test_resolve_invitee_emails_returns_unresolved_names():
    config = GooglePermissionsConfig()
    config.calendar.people = [
        GoogleCalendarBinding(
            person_name="Alex",
            calendar_id="hardyaf@gmail.com",
            account_key="alex",
        )
    ]
    accounts = [GoogleCalendarAccountPolicy(account_key="alex", account_email="hardyaf@gmail.com")]

    resolved, unresolved = _resolve_invitee_emails(
        invitees=["Alex", "Unknown Person"],
        config=config,
        accounts=accounts,
    )

    assert resolved == ["hardyaf@gmail.com"]
    assert unresolved == ["Unknown Person"]
