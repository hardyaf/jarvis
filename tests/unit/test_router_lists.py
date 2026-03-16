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


def test_parse_remove_from_list_command():
    assert router._parse_remove_from_list_command("remove milk from groceries") == ("milk", "groceries")
    assert router._parse_remove_from_list_command("delete finish taxes from to-do list") == (
        "finish taxes",
        "to-do",
    )
    assert router._parse_remove_from_list_command("show groceries") is None


def test_parse_mark_complete_and_open_and_clear_commands():
    assert router._parse_mark_complete_command("mark finish taxes as done in to-do") == (
        "finish taxes",
        "to-do",
    )
    assert router._parse_mark_open_command("undo finish taxes in to-do") == (
        "finish taxes",
        "to-do",
    )
    assert router._parse_clear_list_command("clear groceries") == ("groceries", None)
    assert router._parse_clear_list_command("clear done items from to-do") == ("to-do", "done")
    assert router._parse_clear_list_command("show groceries") is None


def test_parse_show_list_command():
    assert router._parse_show_list_command("show groceries") == "groceries"
    assert router._parse_show_list_command("get list hardware") == "hardware"
    assert router._parse_show_list_command("show groceries list") == "groceries"
    assert router._parse_show_list_command("add milk to groceries") is None


def test_parse_delete_list_command():
    assert router._parse_delete_list_command("delete list groceries") == "groceries"
    assert router._parse_delete_list_command("remove list to-do") == "to-do"
    assert router._parse_delete_list_command("drop hardware list") == "hardware"
    assert router._parse_delete_list_command("delete milk from groceries") is None


def test_normalize_spoken_command_variants():
    assert (
        router._normalize_spoken_command("Jarvis, can you show me my groceries list please?")
        == "show groceries"
    )
    assert router._normalize_spoken_command("Jarvis please add milk on my groceries list") == (
        "add milk to groceries"
    )
    assert router._normalize_spoken_command("Jarvis, show me weekly calendar for Alex") == (
        "view weekly calendar for Alex"
    )
    assert router._normalize_spoken_command(
        "Jarvis schedule calendar event title: Team Sync; subject: Weekly update"
    ) == "add calendar event title: Team Sync; subject: Weekly update"
    assert router._normalize_spoken_command("Jarvis can you show me the calendar for Alex") == (
        "view Alex calendar"
    )
    assert router._normalize_spoken_command(
        "Jarvis add an event on Alex's calendar Tuesday night Dems meeting Invite Natasha"
    ) == "add calendar event person: Alex's; Tuesday night Dems meeting Invite Natasha"
    assert router._normalize_spoken_command(
        "Jarvis can you add a calendar event to this Tuesday on Alex's calendar for the icdp at 6:00 p.m."
    ) == "add calendar event person: Alex's; this Tuesday for the icdp at 6:00 p.m"
    assert router._normalize_spoken_command(
        "Jarvis can you display Alex's calendar for the week for me"
    ) == "view Alex's calendar for the week for me"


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


def test_route_request_handles_remove_list_command(monkeypatch):
    def fake_remove_list_item(list_name: str, item_text: str):
        return {
            "status": "ok",
            "list_name": list_name,
            "item_text": item_text,
            "removed_count": 1,
        }

    monkeypatch.setattr(router, "remove_list_item", fake_remove_list_item)
    provider = StubProvider()

    result = router.route_request(AskRequest(text="remove milk from groceries"), provider)

    assert result["route"] == "direct_tool"
    assert result["tool"] == "lists.remove_list_item"
    assert result["result"]["list_name"] == "groceries"
    assert result["result"]["item_text"] == "milk"
    assert result["result"]["removed_count"] == 1


def test_route_request_handles_mark_complete_list_command(monkeypatch):
    def fake_mark_list_item_complete(list_name: str, item_text: str):
        return {
            "status": "ok",
            "list_name": list_name,
            "item_text": item_text,
            "matched_count": 1,
            "updated_count": 1,
            "new_status": "done",
        }

    monkeypatch.setattr(router, "mark_list_item_complete", fake_mark_list_item_complete)
    provider = StubProvider()

    result = router.route_request(AskRequest(text="mark milk as done in groceries"), provider)

    assert result["route"] == "direct_tool"
    assert result["tool"] == "lists.mark_list_item_complete"
    assert result["result"]["list_name"] == "groceries"
    assert result["result"]["item_text"] == "milk"


def test_route_request_handles_mark_open_list_command(monkeypatch):
    def fake_mark_list_item_open(list_name: str, item_text: str):
        return {
            "status": "ok",
            "list_name": list_name,
            "item_text": item_text,
            "matched_count": 1,
            "updated_count": 1,
            "new_status": "open",
        }

    monkeypatch.setattr(router, "mark_list_item_open", fake_mark_list_item_open)
    provider = StubProvider()

    result = router.route_request(AskRequest(text="undo milk in groceries"), provider)

    assert result["route"] == "direct_tool"
    assert result["tool"] == "lists.mark_list_item_open"
    assert result["result"]["list_name"] == "groceries"
    assert result["result"]["item_text"] == "milk"


def test_route_request_handles_clear_list_command(monkeypatch):
    def fake_clear_list_items(list_name: str, status: str | None = None):
        return {
            "status": "ok",
            "list_name": list_name,
            "removed_count": 3,
            "filter_status": status,
        }

    monkeypatch.setattr(router, "clear_list_items", fake_clear_list_items)
    provider = StubProvider()

    result = router.route_request(AskRequest(text="clear done items from to-do"), provider)

    assert result["route"] == "direct_tool"
    assert result["tool"] == "lists.clear_list_items"
    assert result["result"]["list_name"] == "to-do"
    assert result["result"]["filter_status"] == "done"
    assert result["result"]["removed_count"] == 3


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


def test_route_request_handles_delete_list_command(monkeypatch):
    def fake_delete_list(list_name: str):
        return {
            "status": "ok",
            "list_name": list_name,
            "removed_item_count": 3,
            "deleted_list": True,
        }

    monkeypatch.setattr(router, "delete_list", fake_delete_list)
    provider = StubProvider()

    result = router.route_request(AskRequest(text="delete list to-do"), provider)

    assert result["route"] == "direct_tool"
    assert result["tool"] == "lists.delete_list"
    assert result["result"]["list_name"] == "to-do"
    assert result["result"]["removed_item_count"] == 3


def test_route_request_handles_natural_language_add_list(monkeypatch):
    def fake_add_list_item(list_name: str, item_text: str, quantity: str | None = None):
        return {"list_name": list_name, "item_text": item_text, "quantity": quantity}

    monkeypatch.setattr(router, "add_list_item", fake_add_list_item)
    provider = StubProvider()

    result = router.route_request(
        AskRequest(text="Jarvis, can you add milk to my groceries list please?"),
        provider,
    )

    assert result["route"] == "direct_tool"
    assert result["tool"] == "lists.add_list_item"
    assert result["result"]["list_name"] == "groceries"
    assert result["result"]["item_text"] == "milk"


def test_route_request_handles_natural_language_show_list(monkeypatch):
    def fake_get_list_items(list_name: str):
        return {"list_name": list_name, "items": [{"item_text": "milk"}]}

    monkeypatch.setattr(router, "get_list_items", fake_get_list_items)
    provider = StubProvider()

    result = router.route_request(
        AskRequest(text="Jarvis, show me my groceries list"),
        provider,
    )

    assert result["route"] == "direct_tool"
    assert result["tool"] == "lists.get_list_items"
    assert result["result"]["list_name"] == "groceries"


def test_route_request_uses_qwen_list_batch_fallback_for_multiline_todo(monkeypatch):
    added = []

    def fake_add_list_item(list_name: str, item_text: str, quantity: str | None = None):
        added.append((list_name, item_text, quantity))
        return {"list_name": list_name, "item_text": item_text, "quantity": quantity}

    monkeypatch.setattr(router, "add_list_item", fake_add_list_item)
    monkeypatch.setattr(
        router,
        "infer_family_intent_via_local_nlu",
        lambda text, context=None: {"category": "unknown", "intent": "unknown"},
    )
    monkeypatch.setattr(
        router,
        "extract_list_fields_via_local_nlu",
        lambda text, context=None: {
            "intent": "list_add",
            "list_name": "to-do",
            "items": ["finish taxes", "POA late fee", "quest diagnostics"],
        },
    )
    provider = StubProvider()

    result = router.route_request(
        AskRequest(
            text=(
                "jarvis make a to-do list for me with the following items:\n"
                "-finish taxes\n"
                "-POA late fee\n"
                "-quest diagnostics"
            )
        ),
        provider,
    )

    assert result["route"] == "direct_tool"
    assert result["tool"] == "lists.add_list_items_batch"
    assert result["result"]["list_name"] == "to-do"
    assert result["result"]["count"] == 3
    assert [item for _, item, _ in added] == ["finish taxes", "POA late fee", "quest diagnostics"]


def test_route_request_qwen_list_fallback_missing_list_name_prompts(monkeypatch):
    monkeypatch.setattr(
        router,
        "infer_family_intent_via_local_nlu",
        lambda text, context=None: {"category": "unknown", "intent": "unknown"},
    )
    monkeypatch.setattr(
        router,
        "extract_list_fields_via_local_nlu",
        lambda text, context=None: {
            "intent": "list_add",
            "items": ["finish taxes", "POA late fee"],
        },
    )
    provider = StubProvider()

    result = router.route_request(
        AskRequest(text="make a list with these items: finish taxes, POA late fee"),
        provider,
    )

    assert result["route"] == "direct_tool"
    assert result["tool"] == "lists.add_list_item"
    assert result["result"]["status"] == "needs_input"
    assert "list_name" in result["result"]["missing_fields"]
    assert result["result"]["pending_action"] == "lists.add_list_items_batch"


def test_route_request_uses_qwen_list_remove_fallback(monkeypatch):
    def fake_remove_list_item(list_name: str, item_text: str):
        return {
            "status": "ok",
            "list_name": list_name,
            "item_text": item_text,
            "removed_count": 1,
        }

    monkeypatch.setattr(router, "remove_list_item", fake_remove_list_item)
    monkeypatch.setattr(
        router,
        "infer_family_intent_via_local_nlu",
        lambda text, context=None: {"category": "unknown", "intent": "unknown"},
    )
    monkeypatch.setattr(
        router,
        "extract_list_fields_via_local_nlu",
        lambda text, context=None: {
            "intent": "list_remove",
            "list_name": "to-do",
            "item_text": "finish taxes",
        },
    )
    provider = StubProvider()

    result = router.route_request(
        AskRequest(text="please take finish taxes off my to-do list"),
        provider,
    )

    assert result["route"] == "direct_tool"
    assert result["tool"] == "lists.remove_list_item"
    assert result["result"]["list_name"] == "to-do"
    assert result["result"]["item_text"] == "finish taxes"


def test_route_request_uses_qwen_list_mark_complete_fallback(monkeypatch):
    def fake_mark_list_item_complete(list_name: str, item_text: str):
        return {
            "status": "ok",
            "list_name": list_name,
            "item_text": item_text,
            "matched_count": 1,
            "updated_count": 1,
            "new_status": "done",
        }

    monkeypatch.setattr(router, "mark_list_item_complete", fake_mark_list_item_complete)
    monkeypatch.setattr(
        router,
        "infer_family_intent_via_local_nlu",
        lambda text, context=None: {"category": "unknown", "intent": "unknown"},
    )
    monkeypatch.setattr(
        router,
        "extract_list_fields_via_local_nlu",
        lambda text, context=None: {
            "intent": "list_mark_complete",
            "list_name": "to-do",
            "item_text": "finish taxes",
        },
    )
    provider = StubProvider()

    result = router.route_request(
        AskRequest(text="mark finish taxes done on my to-do list"),
        provider,
    )

    assert result["route"] == "direct_tool"
    assert result["tool"] == "lists.mark_list_item_complete"
    assert result["result"]["list_name"] == "to-do"
    assert result["result"]["item_text"] == "finish taxes"


def test_route_request_uses_qwen_list_clear_fallback(monkeypatch):
    def fake_clear_list_items(list_name: str, status: str | None = None):
        return {"status": "ok", "list_name": list_name, "removed_count": 2, "filter_status": status}

    monkeypatch.setattr(router, "clear_list_items", fake_clear_list_items)
    monkeypatch.setattr(
        router,
        "infer_family_intent_via_local_nlu",
        lambda text, context=None: {"category": "unknown", "intent": "unknown"},
    )
    monkeypatch.setattr(
        router,
        "extract_list_fields_via_local_nlu",
        lambda text, context=None: {
            "intent": "list_clear",
            "list_name": "to-do",
        },
    )
    provider = StubProvider()

    result = router.route_request(
        AskRequest(text="clean up my to-do list"),
        provider,
    )

    assert result["route"] == "direct_tool"
    assert result["tool"] == "lists.clear_list_items"
    assert result["result"]["list_name"] == "to-do"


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
    assert router._parse_calendar_view_command("display Alex's calendar for the week for me") == (
        "weekly",
        "Alex's",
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


def test_parse_add_calendar_event_command_uses_raw_nlu_source_text(monkeypatch):
    captured = {}

    def fake_nlu(text, context=None):
        captured["text"] = text
        return {
            "title": "ICDP",
            "subject": "ICDP",
            "invitees": ["Natasha"],
            "start_at": "this Tuesday at 6:00 p.m.",
            "person_name": "Alex",
        }

    monkeypatch.setattr(router, "extract_calendar_fields_via_local_nlu", fake_nlu)

    parsed = router._parse_add_calendar_event_command(
        "add calendar event person: this Tuesday on Alex's; for the icdp at 6:00 p.m.",
        nlu_source_text="Jarvis can you add a calendar event to this Tuesday on Alex's calendar for the icdp at 6:00 p.m.",
    )

    assert captured["text"] == (
        "Jarvis can you add a calendar event to this Tuesday on Alex's calendar for the icdp at 6:00 p.m."
    )
    assert parsed is not None
    assert parsed["person_name"] == "Alex"
    assert parsed["start_at"] == "this Tuesday at 6:00 p.m."


def test_parse_add_calendar_event_command_keeps_explicit_person_over_nlu(monkeypatch):
    monkeypatch.setattr(
        router,
        "extract_calendar_fields_via_local_nlu",
        lambda text, context=None: {
            "title": "ICDP",
            "subject": "ICDP planning",
            "invitees": ["Natasha"],
            "start_at": "this Tuesday at 6:00 p.m.",
            "person_name": "Jarvis",
        },
    )

    parsed = router._parse_add_calendar_event_command(
        "add calendar event person: Alex's; for this Tuesday for the icdp at 6:00 p.m.",
        nlu_source_text="Jarvis add an event on Alex's calendar for this Tuesday for the icdp at 6:00 p.m.",
    )

    assert parsed is not None
    assert parsed["person_name"] == "Alex's"
    assert parsed["start_at"] == "this Tuesday at 6:00 p.m."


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
    assert parsed["pending_action"] == "lists.add_list_item"

    parsed_show = router._parse_show_list_missing_details("show")
    assert parsed_show is not None
    assert parsed_show["status"] == "needs_input"
    assert "list_name" in parsed_show["missing_fields"]
    assert parsed_show["pending_action"] == "lists.get_list_items"

    parsed_remove = router._parse_remove_from_list_missing_details("remove finish taxes")
    assert parsed_remove is not None
    assert parsed_remove["status"] == "needs_input"
    assert "list_name" in parsed_remove["missing_fields"]
    assert parsed_remove["pending_action"] == "lists.remove_list_item"

    parsed_mark_done = router._parse_mark_complete_missing_details("mark finish taxes as done")
    assert parsed_mark_done is not None
    assert parsed_mark_done["status"] == "needs_input"
    assert "list_name" in parsed_mark_done["missing_fields"]
    assert parsed_mark_done["pending_action"] == "lists.mark_list_item_complete"

    parsed_mark_open = router._parse_mark_open_missing_details("undo finish taxes")
    assert parsed_mark_open is not None
    assert parsed_mark_open["status"] == "needs_input"
    assert "list_name" in parsed_mark_open["missing_fields"]
    assert parsed_mark_open["pending_action"] == "lists.mark_list_item_open"

    parsed_clear = router._parse_clear_list_missing_details("clear list")
    assert parsed_clear is not None
    assert parsed_clear["status"] == "needs_input"
    assert "list_name" in parsed_clear["missing_fields"]
    assert parsed_clear["pending_action"] == "lists.clear_list_items"

    parsed_delete = router._parse_delete_list_missing_details("delete list")
    assert parsed_delete is not None
    assert parsed_delete["status"] == "needs_input"
    assert "list_name" in parsed_delete["missing_fields"]
    assert parsed_delete["pending_action"] == "lists.delete_list"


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


def test_route_request_handles_natural_language_calendar_for_person(monkeypatch):
    def fake_get_calendar_view(person_name: str | None = None, window: str = "daily"):
        return {"status": "ok", "person_name": person_name or "all", "window": window, "summary": "ok"}

    monkeypatch.setattr(router, "get_calendar_view", fake_get_calendar_view)
    provider = StubProvider()

    result = router.route_request(
        AskRequest(text="Jarvis can you show me the calendar for Alex"),
        provider,
    )
    assert result["route"] == "direct_tool"
    assert result["tool"] == "calendar.get_calendar_view"
    assert result["result"]["person_name"] == "Alex"
    assert result["result"]["window"] == "weekly"

    display_result = router.route_request(
        AskRequest(text="Jarvis can you display Alex's calendar for the week for me"),
        provider,
    )
    assert display_result["route"] == "direct_tool"
    assert display_result["tool"] == "calendar.get_calendar_view"
    assert display_result["result"]["person_name"] == "Alex's"
    assert display_result["result"]["window"] == "weekly"


def test_route_request_asks_for_disambiguation_when_family_intent_unknown(monkeypatch):
    monkeypatch.setattr(
        router,
        "infer_family_intent_via_local_nlu",
        lambda text, context=None: {"category": "unknown", "intent": "unknown"},
    )
    monkeypatch.setattr(
        router,
        "extract_list_fields_via_local_nlu",
        lambda text, context=None: None,
    )
    provider = StubProvider()
    result = router.route_request(AskRequest(text="Jarvis schedule it"), provider)

    assert result["route"] == "direct_tool"
    assert result["tool"] == "intent.disambiguation"
    assert result["result"]["status"] == "needs_input"
    assert result["result"]["pending_action"] == "intent.disambiguation"


def test_route_request_resolves_disambiguation_with_local_nlu(monkeypatch):
    monkeypatch.setattr(
        router,
        "infer_family_intent_via_local_nlu",
        lambda text, context=None: {
            "category": "calendar",
            "intent": "calendar_view",
            "rewritten_command": "view weekly calendar for Alex",
        },
    )
    monkeypatch.setattr(
        router,
        "get_calendar_view",
        lambda person_name=None, window="daily": {
            "status": "ok",
            "person_name": person_name,
            "window": window,
            "summary": "ok",
        },
    )
    provider = StubProvider()

    result = router.route_request(
        AskRequest(
            text="calendar",
            context={
                "pending_action": "intent.disambiguation",
                "collected": {"original_text": "Jarvis schedule it", "attempts": 1},
            },
        ),
        provider,
    )

    assert result["route"] == "direct_tool"
    assert result["tool"] == "calendar.get_calendar_view"
    assert result["result"]["window"] == "weekly"
    assert result["result"]["person_name"] == "Alex"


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


def test_route_request_handles_natural_language_schedule_calendar_event(monkeypatch):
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
                "Jarvis schedule calendar event title: Team Sync; subject: Weekly update; "
                "invitees: a@x.com; start: 2026-03-20 14:00; person: Alex"
            )
        ),
        provider,
    )
    assert result["route"] == "direct_tool"
    assert result["tool"] == "calendar.add_calendar_event"
    assert result["result"]["status"] == "created"
    assert result["result"]["title"] == "Team Sync"


def test_route_request_natural_language_event_on_calendar_prompts_for_missing_fields(monkeypatch):
    monkeypatch.setattr(router, "extract_calendar_fields_via_local_nlu", lambda text, context=None: None)
    provider = StubProvider()

    result = router.route_request(
        AskRequest(text="Jarvis add an event on Alex's calendar Tuesday night Dems meeting Invite Natasha"),
        provider,
    )

    assert result["route"] == "direct_tool"
    assert result["tool"] == "calendar.add_calendar_event"
    assert result["result"]["status"] == "needs_input"
    assert "start_at" in result["result"]["missing_fields"]
    assert result["result"]["pending_action"] == "calendar.add_calendar_event"


def test_route_request_natural_language_calendar_event_day_then_person_not_list(monkeypatch):
    monkeypatch.setattr(router, "extract_calendar_fields_via_local_nlu", lambda text, context=None: None)
    provider = StubProvider()

    result = router.route_request(
        AskRequest(
            text="Jarvis add a calendar event on Tuesday on Alex's calendar for icdp at 6:00 p.m."
        ),
        provider,
    )

    assert result["route"] == "direct_tool"
    assert result["tool"] == "calendar.add_calendar_event"
    assert result["result"]["status"] == "needs_input"


def test_route_request_natural_language_calendar_event_day_then_person_uses_nlu(monkeypatch):
    def fake_nlu(text, context=None):
        return {
            "title": "ICDP",
            "subject": "ICDP planning",
            "invitees": ["Natasha"],
            "start_at": "this Tuesday at 6:00 p.m.",
            "person_name": "Alex",
        }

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
            "person_name": person_name,
        }

    monkeypatch.setattr(router, "extract_calendar_fields_via_local_nlu", fake_nlu)
    monkeypatch.setattr(router, "add_calendar_event", fake_add_calendar_event)
    provider = StubProvider()

    result = router.route_request(
        AskRequest(
            text="Jarvis can you add a calendar event to this Tuesday on Alex's calendar for the icdp at 6:00 p.m."
        ),
        provider,
    )

    assert result["route"] == "direct_tool"
    assert result["tool"] == "calendar.add_calendar_event"
    assert result["result"]["status"] == "created"
    assert result["result"]["person_name"] in {"Alex", "Alex's"}


def test_route_request_natural_language_calendar_event_does_not_use_jarvis_as_person(monkeypatch):
    captured = {}

    def fake_nlu(text, context=None):
        return {
            "title": "ICDP",
            "subject": "ICDP planning",
            "invitees": ["Natasha"],
            "start_at": "this Tuesday at 6:00 p.m.",
            "person_name": "Jarvis",
        }

    def fake_add_calendar_event(
        title: str,
        subject: str,
        invitees: list[str],
        start_at: str,
        end_at: str | None = None,
        person_name: str | None = None,
    ):
        captured["person_name"] = person_name
        return {
            "status": "created",
            "title": title,
            "subject": subject,
            "invitees": invitees,
            "start_at": start_at,
            "end_at": end_at,
            "person_name": person_name,
        }

    monkeypatch.setattr(router, "extract_calendar_fields_via_local_nlu", fake_nlu)
    monkeypatch.setattr(router, "add_calendar_event", fake_add_calendar_event)
    provider = StubProvider()

    result = router.route_request(
        AskRequest(text="Jarvis add an event on Alex's calendar for this Tuesday for the icdp at 6:00 p.m."),
        provider,
    )

    assert result["route"] == "direct_tool"
    assert result["tool"] == "calendar.add_calendar_event"
    assert result["result"]["status"] == "created"
    assert captured["person_name"] == "Alex's"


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


def test_route_request_single_missing_start_uses_direct_time_reply_over_nlu(monkeypatch):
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

    def fake_nlu(text, context=None):
        # Simulate stale/hallucinated NLU reusing old bad context.
        return {"start_at": "for to this Tuesday For the icdp meeting at 6 PM"}

    monkeypatch.setattr(router, "add_calendar_event", fake_add_calendar_event)
    monkeypatch.setattr(router, "extract_calendar_fields_via_local_nlu", fake_nlu)
    provider = StubProvider()

    follow = router.route_request(
        AskRequest(
            text="This Tuesday at 6:00 p.m.",
            context={
                "pending_action": "calendar.add_calendar_event",
                "collected": {
                    "title": "ICDP meeting",
                    "subject": "ICDP meeting",
                    "invitees": ["hardyaf@gmail.com"],
                    "start_at": "for to this Tuesday For the icdp meeting at 6 PM",
                    "end_at": None,
                    "person_name": "Alex",
                },
                "missing_fields": ["start_at"],
            },
        ),
        provider,
    )

    assert follow["result"]["status"] == "created"
    assert captured["start_at"] == "This Tuesday at 6:00 p.m"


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
    assert result["result"]["pending_action"] == "lists.add_list_item"


def test_route_request_continues_mark_complete_with_list_followup_context(monkeypatch):
    captured = {}

    def fake_mark_list_item_complete(list_name: str, item_text: str):
        captured["list_name"] = list_name
        captured["item_text"] = item_text
        return {
            "status": "ok",
            "list_name": list_name,
            "item_text": item_text,
            "matched_count": 1,
            "updated_count": 1,
            "new_status": "done",
        }

    monkeypatch.setattr(router, "mark_list_item_complete", fake_mark_list_item_complete)
    provider = StubProvider()

    first = router.route_request(AskRequest(text="mark quest diagnostics as complete"), provider)
    assert first["tool"] == "lists.mark_list_item_complete"
    assert first["result"]["status"] == "needs_input"
    assert first["result"]["pending_action"] == "lists.mark_list_item_complete"
    assert first["result"]["collected"]["item"] == "quest diagnostics"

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


def test_route_request_continues_delete_list_with_followup_context(monkeypatch):
    captured = {}

    def fake_delete_list(list_name: str):
        captured["list_name"] = list_name
        return {
            "status": "ok",
            "list_name": list_name,
            "removed_item_count": 2,
            "deleted_list": True,
        }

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


def test_route_request_list_followup_context_allows_explicit_new_command(monkeypatch):
    def fake_get_list_items(list_name: str):
        return {"list_name": list_name, "items": [{"item_text": "milk"}]}

    monkeypatch.setattr(router, "get_list_items", fake_get_list_items)
    provider = StubProvider()

    follow = router.route_request(
        AskRequest(
            text="show groceries",
            context={
                "pending_action": "lists.mark_list_item_complete",
                "collected": {"item": "quest diagnostics"},
                "missing_fields": ["list_name"],
            },
        ),
        provider,
    )

    assert follow["tool"] == "lists.get_list_items"
    assert follow["result"]["list_name"] == "groceries"
