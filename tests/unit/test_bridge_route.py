from fastapi.testclient import TestClient

from app.api.routes import bridge as bridge_route
from app.main import app

client = TestClient(app)


def test_bridge_invoke_lists_get_items(monkeypatch):
    monkeypatch.setattr(
        bridge_route,
        "get_list_items",
        lambda list_name: {"list_name": list_name, "items": [{"item_text": "milk"}]},
    )

    response = client.post(
        "/bridge/invoke",
        json={"tool": "lists.get_list_items", "args": {"list_name": "groceries"}},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["ok"] is True
    assert payload["result"]["list_name"] == "groceries"
    assert payload["result"]["items"][0]["item_text"] == "milk"


def test_bridge_invoke_calendar_summary(monkeypatch):
    monkeypatch.setattr(bridge_route, "get_calendar_summary", lambda person_name=None: "Alex summary")

    response = client.post(
        "/bridge/invoke",
        json={"tool": "calendar.get_calendar_summary", "args": {"person_name": "Alex"}},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["ok"] is True
    assert payload["result"]["summary"] == "Alex summary"


def test_bridge_unknown_tool_returns_404():
    response = client.post(
        "/bridge/invoke",
        json={"tool": "nope.tool", "args": {}},
    )
    assert response.status_code == 404
