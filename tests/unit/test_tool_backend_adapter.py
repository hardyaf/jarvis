from app.tools import tool_backend_adapter as adapter


def test_lists_backend_defaults_to_jarvis(monkeypatch):
    monkeypatch.setattr(adapter.settings, "lists_backend", "jarvis")
    monkeypatch.setattr(
        adapter.jarvis_lists_service,
        "add_list_item",
        lambda list_name, item_text, quantity=None: {
            "status": "ok",
            "list_name": list_name,
            "item_text": item_text,
            "quantity": quantity,
            "backend": "jarvis",
        },
    )

    result = adapter.add_list_item("groceries", "milk", "2")
    assert result["status"] == "ok"
    assert result["backend"] == "jarvis"


def test_unknown_lists_backend_falls_back_to_jarvis(monkeypatch):
    monkeypatch.setattr(adapter.settings, "lists_backend", "something-else")
    monkeypatch.setattr(
        adapter.jarvis_lists_service,
        "get_list_items",
        lambda list_name: {"list_name": list_name, "items": [{"item_text": "bread"}]},
    )

    result = adapter.get_list_items("groceries")
    assert result["list_name"] == "groceries"
    assert result["items"][0]["item_text"] == "bread"


def test_moltbot_lists_backend_requires_bridge_url(monkeypatch):
    monkeypatch.setattr(adapter.settings, "lists_backend", "moltbot")
    monkeypatch.setattr(adapter.settings, "moltbot_bridge_url", "")

    result = adapter.get_list_items("to-do")
    assert result["status"] == "error"
    assert "MOLTBOT_BRIDGE_URL" in result["message"]


def test_moltbot_calendar_summary_extracts_summary_field(monkeypatch):
    monkeypatch.setattr(adapter.settings, "calendar_backend", "moltbot")
    monkeypatch.setattr(
        adapter,
        "_invoke_moltbot_tool",
        lambda tool, args: {"summary": "Alex's daily calendar:\n- Team Sync"},
    )

    result = adapter.get_calendar_summary("Alex")
    assert "Alex's daily calendar" in result


def test_moltbot_lists_backend_unwraps_details_payload(monkeypatch):
    monkeypatch.setattr(adapter.settings, "lists_backend", "moltbot")
    monkeypatch.setattr(
        adapter,
        "_invoke_moltbot_tool",
        lambda tool, args: {
            "content": [{"type": "text", "text": '{"status":"ok"}'}],
            "details": {"status": "ok", "list_name": "groceries", "items": []},
        },
    )

    result = adapter.get_list_items("groceries")
    assert result["status"] == "ok"
    assert result["list_name"] == "groceries"
