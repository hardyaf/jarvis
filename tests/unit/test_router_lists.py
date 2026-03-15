from app.core import router
from app.schemas.api import AskRequest


class StubProvider:
    name = "stub"

    def ask(self, task_type: str, prompt: str, context: dict | None = None):
        return "provider-fallback"


def test_parse_add_to_list_command():
    assert router._parse_add_to_list_command("add milk to groceries") == ("milk", "groceries")
    assert router._parse_add_to_list_command("add  greek yogurt  to  costco list") == (
        "greek yogurt",
        "costco list",
    )
    assert router._parse_add_to_list_command("show groceries") is None


def test_parse_show_list_command():
    assert router._parse_show_list_command("show groceries") == "groceries"
    assert router._parse_show_list_command("get list hardware") == "hardware"
    assert router._parse_show_list_command("show groceries list") == "groceries"
    assert router._parse_show_list_command("add milk to groceries") is None


def test_route_request_handles_add_list_command(monkeypatch):
    def fake_add_list_item(list_name: str, item_text: str, quantity: str | None = None):
        return {"list_name": list_name, "item_text": item_text, "quantity": quantity}

    monkeypatch.setattr(router, "add_list_item", fake_add_list_item)
    provider = StubProvider()

    result = router.route_request(AskRequest(text="add milk to groceries"), provider)

    assert result["route"] == "direct_tool"
    assert result["tool"] == "lists.add_list_item"
    assert result["result"]["list_name"] == "groceries"
    assert result["result"]["item_text"] == "milk"


def test_route_request_handles_show_list_command(monkeypatch):
    def fake_get_list_items(list_name: str):
        return {"list_name": list_name, "items": [{"item_text": "milk"}]}

    monkeypatch.setattr(router, "get_list_items", fake_get_list_items)
    provider = StubProvider()

    result = router.route_request(AskRequest(text="show groceries"), provider)

    assert result["route"] == "direct_tool"
    assert result["tool"] == "lists.get_list_items"
    assert result["result"]["list_name"] == "groceries"
    assert len(result["result"]["items"]) == 1


def test_parse_calendar_view_command():
    assert router._parse_calendar_view_command("view daily calendar") == ("daily", None)
    assert router._parse_calendar_view_command("show weekly calandar for Alex") == (
        "weekly",
        "Alex",
    )
    assert router._parse_calendar_view_command("view Alex calandar") == ("weekly", "Alex")
    assert router._parse_calendar_view_command("view Natasha daily calendar") == (
        "daily",
        "Natasha",
    )
    assert router._parse_calendar_view_command("show groceries") is None


def test_parse_add_calendar_event_command():
    parsed = router._parse_add_calendar_event_command(
        "add calendar event title: Sprint Sync; subject: Weekly update; invitees: a@x.com,b@y.com; start: 2026-03-20 14:00; end: 2026-03-20 15:00; person: Alex"
    )
    assert parsed is not None
    assert parsed["title"] == "Sprint Sync"
    assert parsed["subject"] == "Weekly update"
    assert parsed["invitees"] == ["a@x.com", "b@y.com"]
    assert parsed["start_at"] == "2026-03-20 14:00"
    assert parsed["end_at"] == "2026-03-20 15:00"
    assert parsed["person_name"] == "Alex"


def test_parse_add_calendar_event_command_with_loose_inline_fields():
    parsed = router._parse_add_calendar_event_command(
        "add calandar event Title:AYSO 4v4 subject: Alex AYSO planning invitees Alex start Monday March 16 at 6:30pm person Alex"
    )
    assert parsed is not None
    assert parsed["title"] == "AYSO 4v4"
    assert parsed["subject"] == "Alex AYSO planning"
    assert parsed["invitees"] == ["Alex"]
    assert parsed["start_at"] == "Monday March 16 at 6:30pm"
    assert parsed["person_name"] == "Alex"


def test_parse_add_calendar_event_command_uses_nlu_fallback(monkeypatch):
    monkeypatch.setattr(
        router,
        "extract_calendar_fields_via_local_nlu",
        lambda text, context=None: {
            "title": "AYSO 4v4",
            "subject": "Alex AYSO planning",
            "invitees": ["Alex"],
            "start_at": "Monday March 16 at 6:30pm",
            "person_name": "Alex",
        },
    )
    parsed = router._parse_add_calendar_event_command(
        "add calandar event let's plan ayso with alex next monday evening"
    )
    assert parsed is not None
    assert parsed["title"] == "AYSO 4v4"
    assert parsed["subject"] == "Alex AYSO planning"
    assert parsed["invitees"] == ["Alex"]
    assert parsed["start_at"] == "Monday March 16 at 6:30pm"


def test_parse_add_calendar_event_command_requires_start(monkeypatch):
    monkeypatch.setattr(router, "extract_calendar_fields_via_local_nlu", lambda text, context=None: None)
    parsed = router._parse_add_calendar_event_command(
        "add calendar event title: Sprint Sync; subject: Weekly update; invitees: a@x.com,b@y.com; person: Alex"
    )
    assert parsed is not None
    assert parsed["status"] == "needs_input"
    assert "start_at" in parsed["missing_fields"]
    assert parsed["pending_action"] == "calendar.add_calendar_event"
    assert parsed["collected"]["title"] == "Sprint Sync"


def test_parse_add_to_list_missing_details():
    parsed = router._parse_add_to_list_missing_details("add milk")
    assert parsed is not None
    assert parsed["status"] == "needs_input"
    assert "list_name" in parsed["missing_fields"]

    parsed_show = router._parse_show_list_missing_details("show")
    assert parsed_show is not None
    assert parsed_show["status"] == "needs_input"
    assert "list_name" in parsed_show["missing_fields"]


def test_parse_calendar_view_missing_details():
    parsed = router._parse_calendar_view_missing_details("view calendar")
    assert parsed is not None
    assert parsed["status"] == "needs_input"
    assert "window" in parsed["missing_fields"]


def test_route_request_handles_calendar_view(monkeypatch):
    def fake_get_calendar_view(person_name: str | None = None, window: str = "daily"):
        return {"status": "ok", "person_name": person_name or "Alex", "window": window, "summary": "ok"}

    monkeypatch.setattr(router, "get_calendar_view", fake_get_calendar_view)
    provider = StubProvider()

    result = router.route_request(AskRequest(text="view weekly calendar for Alex"), provider)
    assert result["route"] == "direct_tool"
    assert result["tool"] == "calendar.get_calendar_view"
    assert result["result"]["window"] == "weekly"

    person_first = router.route_request(AskRequest(text="view Alex calendar"), provider)
    assert person_first["route"] == "direct_tool"
    assert person_first["tool"] == "calendar.get_calendar_view"
    assert person_first["result"]["window"] == "weekly"
    assert person_first["result"]["person_name"] == "Alex"

    missing_view = router.route_request(AskRequest(text="view calendar"), provider)
    assert missing_view["route"] == "direct_tool"
    assert missing_view["tool"] == "calendar.get_calendar_view"
    assert missing_view["result"]["status"] == "needs_input"


def test_route_request_handles_add_calendar_event(monkeypatch):
    def fake_add_calendar_event(
        title: str,
        subject: str,
        invitees: list[str],
        start_at: str,
        end_at: str | None = None,
        person_name: str | None = None,
    ):
        return {
            "status": "created",
            "title": title,
            "subject": subject,
            "invitees": invitees,
            "start_at": start_at,
            "end_at": end_at,
            "person_name": person_name or "Alex",
        }

    monkeypatch.setattr(router, "add_calendar_event", fake_add_calendar_event)
    provider = StubProvider()

    result = router.route_request(
        AskRequest(
            text=(
                "add calendar event title: Sprint Sync; subject: Weekly update; "
                "invitees: a@x.com,b@y.com; start: 2026-03-20 14:00; end: 2026-03-20 15:00; person: Alex"
            )
        ),
        provider,
    )
    assert result["route"] == "direct_tool"
    assert result["tool"] == "calendar.add_calendar_event"
    assert result["result"]["status"] == "created"
    assert len(result["result"]["invitees"]) == 2
    assert result["result"]["start_at"] == "2026-03-20 14:00"


def test_route_request_continues_calendar_add_event_with_context(monkeypatch):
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
                "person_name": person_name,
            }
        )
        return {"status": "created", "title": title, "invitees": invitees, "person_name": person_name}

    monkeypatch.setattr(router, "add_calendar_event", fake_add_calendar_event)
    monkeypatch.setattr(router, "extract_calendar_fields_via_local_nlu", lambda text, context=None: None)
    provider = StubProvider()

    first = router.route_request(
        AskRequest(text="add calendar event title: Team Sync; subject: Date Night; invitees: Alex; person: Alex"),
        provider,
    )
    assert first["result"]["status"] == "needs_input"

    follow = router.route_request(
        AskRequest(
            text="when: Monday March 16 at 6:30pm",
            context={
                "pending_action": "calendar.add_calendar_event",
                "collected": first["result"]["collected"],
                "missing_fields": first["result"]["missing_fields"],
            },
        ),
        provider,
    )

    assert follow["route"] == "direct_tool"
    assert follow["tool"] == "calendar.add_calendar_event"
    assert follow["result"]["status"] == "created"
    assert captured["title"] == "Team Sync"
    assert captured["subject"] == "Date Night"
    assert captured["invitees"] == ["Alex"]
    assert captured["start_at"] == "Monday March 16 at 6:30pm"


def test_route_request_continues_calendar_add_event_with_nlu_fallback(monkeypatch):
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
                "person_name": person_name,
            }
        )
        return {"status": "created", "title": title, "invitees": invitees, "person_name": person_name}

    monkeypatch.setattr(router, "add_calendar_event", fake_add_calendar_event)
    def fake_nlu(text, context=None):
        context = context or {}
        intent = str(context.get("intent") or "")
        if intent.endswith(".followup"):
            return {"start_at": "Monday March 16 at 6:30pm"}
        return None

    monkeypatch.setattr(router, "extract_calendar_fields_via_local_nlu", fake_nlu)
    provider = StubProvider()

    first = router.route_request(
        AskRequest(text="add calendar event title: Team Sync; subject: Date Night; invitees: Alex; person: Alex"),
        provider,
    )
    assert first["result"]["status"] == "needs_input"

    follow = router.route_request(
        AskRequest(
            text="that works",
            context={
                "pending_action": "calendar.add_calendar_event",
                "collected": first["result"]["collected"],
                "missing_fields": first["result"]["missing_fields"],
            },
        ),
        provider,
    )

    assert follow["result"]["status"] == "created"
    assert captured["start_at"] == "Monday March 16 at 6:30pm"


def test_route_request_add_calendar_event_requires_person_then_continues(monkeypatch):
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
                "person_name": person_name,
            }
        )
        return {"status": "created", "title": title, "invitees": invitees, "person_name": person_name}

    monkeypatch.setattr(router, "add_calendar_event", fake_add_calendar_event)
    monkeypatch.setattr(router, "extract_calendar_fields_via_local_nlu", lambda text, context=None: None)
    provider = StubProvider()

    first = router.route_request(
        AskRequest(
            text=(
                "add calendar event title: Team Sync; subject: Date Night; "
                "invitees: hardyaf@gmail.com; start: 2026-03-20 7pm"
            )
        ),
        provider,
    )
    assert first["result"]["status"] == "needs_input"
    assert "person_name" in first["result"]["missing_fields"]

    follow = router.route_request(
        AskRequest(
            text="Alex",
            context={
                "pending_action": "calendar.add_calendar_event",
                "collected": first["result"]["collected"],
                "missing_fields": first["result"]["missing_fields"],
            },
        ),
        provider,
    )

    assert follow["result"]["status"] == "created"
    assert captured["person_name"] == "Alex"


def test_route_request_continues_calendar_add_event_after_meridiem_clarification(monkeypatch):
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
                "person_name": person_name,
            }
        )
        if start_at == "tomorrow at 6":
            return {
                "status": "needs_input",
                "message": "I can create that calendar event, but I need one quick clarification.",
                "question": "Should `tomorrow at 6` be AM or PM for the start time?",
                "missing_fields": ["start_at"],
                "pending_action": "calendar.add_calendar_event",
                "collected": {
                    "title": title,
                    "subject": subject,
                    "invitees": invitees,
                    "start_at": start_at,
                    "end_at": end_at,
                    "person_name": person_name,
                },
                "ambiguous_time_field": "start_at",
                "ambiguous_time_value": "tomorrow at 6",
            }
        return {"status": "created", "title": title, "invitees": invitees, "person_name": person_name}

    monkeypatch.setattr(router, "add_calendar_event", fake_add_calendar_event)
    def fake_nlu(text, context=None):
        context = context or {}
        # Simulate local NLU trying to keep the original ambiguous value.
        if str(context.get("intent", "")).endswith(".followup"):
            return {"start_at": "tomorrow at 6"}
        return None

    monkeypatch.setattr(router, "extract_calendar_fields_via_local_nlu", fake_nlu)
    provider = StubProvider()

    first = router.route_request(
        AskRequest(
            text=(
                "add calendar event title: Team Sync; subject: Date Night; "
                "invitees: Alex; start: tomorrow at 6; person: Alex"
            )
        ),
        provider,
    )
    assert first["result"]["status"] == "needs_input"
    assert first["result"]["ambiguous_time_field"] == "start_at"

    follow = router.route_request(
        AskRequest(
            text="pm",
            context={
                "pending_action": "calendar.add_calendar_event",
                "collected": first["result"]["collected"],
                "missing_fields": first["result"]["missing_fields"],
                "ambiguous_time_field": first["result"]["ambiguous_time_field"],
                "ambiguous_time_value": first["result"]["ambiguous_time_value"],
            },
        ),
        provider,
    )

    assert follow["result"]["status"] == "created"
    assert captured["start_at"] == "tomorrow at 6 pm"


def test_route_request_handles_missing_add_list_details():
    provider = StubProvider()
    result = router.route_request(AskRequest(text="add milk"), provider)
    assert result["route"] == "direct_tool"
    assert result["tool"] == "lists.add_list_item"
    assert result["result"]["status"] == "needs_input"
    assert "list_name" in result["result"]["missing_fields"]
