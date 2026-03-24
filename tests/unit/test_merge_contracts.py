from app.core import router
from app.schemas.api import AskRequest


class StubProvider:
    name = "stub"

    def ask(self, task_type: str, prompt: str, context: dict | None = None):
        return "provider-fallback"


def test_contract_mark_complete_then_followup_list_name(monkeypatch):
    captured = {}

    def fake_mark_list_item_complete(list_name: str, item_text: str):
        captured["list_name"] = list_name
        captured["item_text"] = item_text
        return {"status": "ok", "list_name": list_name, "item_text": item_text}

    monkeypatch.setattr(router, "mark_list_item_complete", fake_mark_list_item_complete)
    provider = StubProvider()

    first = router.route_request(AskRequest(text="mark quest diagnostics as complete"), provider)
    assert first["tool"] == "lists.mark_list_item_complete"
    assert first["result"]["status"] == "needs_input"
    assert first["result"]["pending_action"] == "lists.mark_list_item_complete"

    follow = router.route_request(
        AskRequest(
            text="to-do",
            context={
                "pending_action": first["result"]["pending_action"],
                "collected": first["result"]["collected"],
                "missing_fields": first["result"]["missing_fields"],
            },
        ),
        provider,
    )
    assert follow["tool"] == "lists.mark_list_item_complete"
    assert follow["result"]["status"] == "ok"
    assert captured["list_name"] == "to-do"
    assert captured["item_text"] == "quest diagnostics"


def test_contract_delete_list_followup(monkeypatch):
    captured = {}

    def fake_delete_list(list_name: str):
        captured["list_name"] = list_name
        return {"status": "ok", "deleted_list": True, "list_name": list_name}

    monkeypatch.setattr(router, "delete_list", fake_delete_list)
    provider = StubProvider()

    first = router.route_request(AskRequest(text="delete list"), provider)
    assert first["tool"] == "lists.delete_list"
    assert first["result"]["status"] == "needs_input"
    assert first["result"]["pending_action"] == "lists.delete_list"

    follow = router.route_request(
        AskRequest(
            text="to-do",
            context={
                "pending_action": first["result"]["pending_action"],
                "collected": first["result"]["collected"],
                "missing_fields": first["result"]["missing_fields"],
            },
        ),
        provider,
    )
    assert follow["tool"] == "lists.delete_list"
    assert follow["result"]["status"] == "ok"
    assert captured["list_name"] == "to-do"


def test_contract_calendar_add_event_followup(monkeypatch):
    captured = {}

    def fake_add_calendar_event(
        title: str,
        subject: str,
        invitees: list[str],
        start_at: str,
        end_at: str | None = None,
        person_name: str | None = None,
    ):
        captured.update(
            {
                "title": title,
                "subject": subject,
                "invitees": invitees,
                "start_at": start_at,
                "end_at": end_at,
                "person_name": person_name,
            }
        )
        return {"status": "created", "title": title}

    monkeypatch.setattr(router, "add_calendar_event", fake_add_calendar_event)
    monkeypatch.setattr(router, "extract_calendar_fields_via_local_nlu", lambda text, context=None: None)
    provider = StubProvider()

    first = router.route_request(
        AskRequest(
            text=(
                "add calendar event title: Team Sync; subject: Weekly update; "
                "invitees: alex@example.com; person: Alex"
            )
        ),
        provider,
    )
    assert first["tool"] == "calendar.add_calendar_event"
    assert first["result"]["status"] == "needs_input"
    assert first["result"]["pending_action"] == "calendar.add_calendar_event"

    follow = router.route_request(
        AskRequest(
            text="start: 2026-03-20 14:00",
            context={
                "pending_action": first["result"]["pending_action"],
                "collected": first["result"]["collected"],
                "missing_fields": first["result"]["missing_fields"],
            },
        ),
        provider,
    )

    assert follow["tool"] == "calendar.add_calendar_event"
    assert follow["result"]["status"] == "created"
    assert captured["person_name"] == "Alex"
    assert captured["start_at"] == "2026-03-20 14:00"
