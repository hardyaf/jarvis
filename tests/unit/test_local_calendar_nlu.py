from app.services.nlu import local_calendar_nlu as nlu


class _StubResponse:
    def __init__(self, payload: dict):
        self._payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self._payload


def test_extract_calendar_fields_via_local_nlu_success(monkeypatch):
    monkeypatch.setattr(nlu.settings, "local_nlu_enabled", True)
    monkeypatch.setattr(nlu.settings, "local_nlu_model", "qwen2.5:3b-instruct")
    monkeypatch.setattr(nlu.settings, "local_model_url", "http://127.0.0.1:11434")
    monkeypatch.setattr(nlu.settings, "local_nlu_timeout_seconds", 5)

    def fake_post(url, json=None, timeout=None):
        assert url.endswith("/api/generate")
        return _StubResponse(
            {
                "response": (
                    '{"title":"Team Sync","subject":"Date Night","invitees":["Alex"],'
                    '"start_at":"Monday March 16 at 6:30pm"}'
                )
            }
        )

    monkeypatch.setattr(nlu.httpx, "post", fake_post)
    extracted = nlu.extract_calendar_fields_via_local_nlu("team sync monday")
    assert extracted is not None
    assert extracted["title"] == "Team Sync"
    assert extracted["subject"] == "Date Night"
    assert extracted["invitees"] == ["Alex"]
    assert extracted["start_at"] == "Monday March 16 at 6:30pm"


def test_extract_calendar_fields_via_local_nlu_returns_none_on_failure(monkeypatch):
    monkeypatch.setattr(nlu.settings, "local_nlu_enabled", True)
    monkeypatch.setattr(nlu.settings, "local_nlu_model", "qwen2.5:3b-instruct")

    def failing_post(url, json=None, timeout=None):
        raise RuntimeError("ollama unavailable")

    monkeypatch.setattr(nlu.httpx, "post", failing_post)
    assert nlu.extract_calendar_fields_via_local_nlu("anything") is None

