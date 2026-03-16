from fastapi.testclient import TestClient

from app.main import app


def test_voice_page_serves_html():
    client = TestClient(app)
    response = client.get("/voice")

    assert response.status_code == 200
    assert "Jarvis Voice Test" in response.text
    assert "Start Listening" in response.text
    assert "I heard:" in response.text


def test_root_redirects_to_voice():
    client = TestClient(app)
    response = client.get("/", follow_redirects=False)

    assert response.status_code == 307
    assert response.headers["location"] == "/voice"


def test_favicon_route_returns_204():
    client = TestClient(app)
    response = client.get("/favicon.ico")

    assert response.status_code == 204
