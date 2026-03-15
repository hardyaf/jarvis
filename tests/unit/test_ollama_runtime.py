from app.services.runtime.ollama_runtime import (
    is_ollama_healthy,
    ollama_health_url,
    parse_command,
)


class _StubResponse:
    def __init__(self, status_code: int):
        self.status_code = status_code


def test_ollama_health_url_appends_tags():
    assert ollama_health_url("http://127.0.0.1:11434") == "http://127.0.0.1:11434/api/tags"


def test_parse_command_handles_windows_style():
    parsed = parse_command("ollama serve")
    assert parsed == ["ollama", "serve"]


def test_is_ollama_healthy_true(monkeypatch):
    def fake_get(url, timeout):
        return _StubResponse(200)

    monkeypatch.setattr("app.services.runtime.ollama_runtime.httpx.get", fake_get)
    assert is_ollama_healthy("http://127.0.0.1:11434")


def test_is_ollama_healthy_false_on_error(monkeypatch):
    def fake_get(url, timeout):
        raise RuntimeError("down")

    monkeypatch.setattr("app.services.runtime.ollama_runtime.httpx.get", fake_get)
    assert not is_ollama_healthy("http://127.0.0.1:11434")

