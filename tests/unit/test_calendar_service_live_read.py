from app.tools.calendar import service
from pathlib import Path


FIXTURES = Path("tests/fixtures/permissions")


def test_get_calendar_view_reads_live_for_all_named_people(monkeypatch):
    monkeypatch.setattr(
        service,
        "_resolve_calendar_people",
        lambda person_name=None: ["Alex", "Natasha"],
    )

    def fake_read_google_calendar_events(person_names=None, window_days=None, now=None):
        assert person_names == ["Alex", "Natasha"]
        assert window_days == 7
        return {
            "status": "ok",
            "people": [
                {
                    "person_name": "Alex",
                    "events": [{"title": "Sprint Sync", "start_at": "2026-03-16T10:00:00-04:00"}],
                    "error": None,
                },
                {
                    "person_name": "Natasha",
                    "events": [],
                    "error": None,
                },
            ],
        }

    monkeypatch.setattr(service, "read_google_calendar_events", fake_read_google_calendar_events)
    monkeypatch.setattr(service, "_calendar_display_timezone", lambda: "America/New_York")

    result = service.get_calendar_view(window="weekly")

    assert result["status"] == "ok"
    assert result["source"] == "google_live"
    assert result["event_count"] == 1
    assert "All named calendars (weekly):" in result["summary"]
    assert "- Alex: Sprint Sync on 16-Mar-2026 10:00am (Monday)" in result["summary"]
    assert "- Natasha: No events found in this range." in result["summary"]


def test_resolve_calendar_people_handles_possessive_name(monkeypatch):
    monkeypatch.setattr(service.settings, "google_permissions_path", str(FIXTURES / "google_multi.yaml"))
    people = service._resolve_calendar_people("Natasha's")
    assert people == ["Natasha"]


def test_get_calendar_view_single_person_handles_live_error(monkeypatch):
    monkeypatch.setattr(service, "_resolve_calendar_people", lambda person_name=None: ["Natasha"])

    def fake_read_google_calendar_events(person_names=None, window_days=None, now=None):
        assert person_names == ["Natasha"]
        assert window_days == 1
        return {
            "status": "ok",
            "people": [
                {
                    "person_name": "Natasha",
                    "events": [],
                    "error": "No calendar binding configured for 'Natasha'.",
                }
            ],
        }

    monkeypatch.setattr(service, "read_google_calendar_events", fake_read_google_calendar_events)
    monkeypatch.setattr(service, "_calendar_display_timezone", lambda: "America/New_York")

    result = service.get_calendar_view(person_name="Natasha", window="daily")

    assert result["status"] == "ok"
    assert "Natasha's daily calendar:" in result["summary"]
    assert "Error: No calendar binding configured for 'Natasha'." in result["summary"]


def test_add_calendar_event_writes_only_to_google(monkeypatch):
    captured = {}

    def fake_create_google_calendar_event(**kwargs):
        captured.update(kwargs)
        return {
            "status": "created",
            "person_name": "Alex",
            "title": kwargs["title"],
            "subject": kwargs["subject"],
            "invitees": kwargs["invitees"],
            "start_at": "2026-03-20T18:00:00Z",
            "end_at": "2026-03-20T19:00:00Z",
        }

    monkeypatch.setattr(service, "create_google_calendar_event", fake_create_google_calendar_event)

    result = service.add_calendar_event(
        title=" Team Sync ",
        subject=" Weekly update ",
        invitees=[" a@x.com ", "b@y.com"],
        start_at="2026-03-20 14:00",
        end_at="2026-03-20 15:00",
        person_name="Alex",
    )

    assert result["status"] == "created"
    assert captured["title"] == "Team Sync"
    assert captured["subject"] == "Weekly update"
    assert captured["invitees"] == ["a@x.com", "b@y.com"]
    assert captured["person_name"] == "Alex"


def test_format_event_when_uses_human_readable_range():
    event = {
        "title": "Date Night",
        "start_at": "2026-03-20T19:30:00-04:00",
        "end_at": "2026-03-20T21:00:00-04:00",
    }
    formatted = service._format_event_when(event, "America/New_York")
    assert formatted == "20-Mar-2026 7:30pm-9:00pm"

    weekday = service._event_weekday_suffix(event, "America/New_York")
    assert weekday == " (Friday)"


def test_add_calendar_event_scope_error_returns_friendly_message(monkeypatch):
    def fake_create_google_calendar_event(**kwargs):
        raise RuntimeError(
            "HttpError 403: Request had insufficient authentication scopes. "
            "reason=insufficientPermissions"
        )

    monkeypatch.setattr(service, "create_google_calendar_event", fake_create_google_calendar_event)

    result = service.add_calendar_event(
        title="Date Night",
        subject="Dinner",
        invitees=["hardyaf@gmail.com"],
        start_at="2026-03-20 19:30",
        person_name="Alex",
    )

    assert result["status"] == "error"
    assert "read-only permission" in result["message"]


def test_add_calendar_event_invalid_start_prompts_for_followup(monkeypatch):
    def fake_create_google_calendar_event(**kwargs):
        raise RuntimeError(
            "Invalid start date/time. Use '2026-03-20 14:30' or ISO."
        )

    monkeypatch.setattr(service, "create_google_calendar_event", fake_create_google_calendar_event)

    result = service.add_calendar_event(
        title="Team Sync",
        subject="Weekly update",
        invitees=["hardyaf@gmail.com"],
        start_at="sometime tomorrow maybe",
        person_name="Alex",
    )

    assert result["status"] == "needs_input"
    assert result["pending_action"] == "calendar.add_calendar_event"
    assert result["missing_fields"] == ["start_at"]
    assert "start date/time" in result["question"]


def test_add_calendar_event_end_must_be_after_start_prompts_for_followup(monkeypatch):
    def fake_create_google_calendar_event(**kwargs):
        raise RuntimeError("End date/time must be after start date/time.")

    monkeypatch.setattr(service, "create_google_calendar_event", fake_create_google_calendar_event)

    result = service.add_calendar_event(
        title="Team Sync",
        subject="Weekly update",
        invitees=["hardyaf@gmail.com"],
        start_at="2026-03-20 19:30",
        end_at="2026-03-20 18:30",
        person_name="Alex",
    )

    assert result["status"] == "needs_input"
    assert result["pending_action"] == "calendar.add_calendar_event"
    assert result["missing_fields"] == ["end_at"]
    assert "How long is the meeting?" in result["question"]


def test_add_calendar_event_invalid_end_prompts_for_duration(monkeypatch):
    def fake_create_google_calendar_event(**kwargs):
        raise RuntimeError(
            "Invalid end date/time. Use duration like '1 hour' or end time like '7pm'."
        )

    monkeypatch.setattr(service, "create_google_calendar_event", fake_create_google_calendar_event)

    result = service.add_calendar_event(
        title="Team Sync",
        subject="Weekly update",
        invitees=["hardyaf@gmail.com"],
        start_at="2026-03-20 19:30",
        end_at="sometime after",
        person_name="Alex",
    )

    assert result["status"] == "needs_input"
    assert result["pending_action"] == "calendar.add_calendar_event"
    assert result["missing_fields"] == ["end_at"]
    assert "How long is the meeting?" in result["question"]


def test_add_calendar_event_asks_for_meridiem_when_time_is_ambiguous(monkeypatch):
    def fake_create_google_calendar_event(**kwargs):
        raise RuntimeError("AMBIGUOUS_MERIDIEM|start_at|tomorrow at 6")

    monkeypatch.setattr(service, "create_google_calendar_event", fake_create_google_calendar_event)

    result = service.add_calendar_event(
        title="Team Sync",
        subject="Weekly update",
        invitees=["hardyaf@gmail.com"],
        start_at="tomorrow at 6",
        person_name="Alex",
    )

    assert result["status"] == "needs_input"
    assert result["pending_action"] == "calendar.add_calendar_event"
    assert result["missing_fields"] == ["start_at"]
    assert "AM or PM" in result["question"]
    assert result["ambiguous_time_field"] == "start_at"
    assert result["ambiguous_time_value"] == "tomorrow at 6"
    assert result["collected"]["start_at"] == "tomorrow at 6"
