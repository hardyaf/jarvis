from pathlib import Path

from app.services.permissions.service import (
    find_google_calendar_account,
    find_google_calendar_binding,
    list_calendar_accounts,
    list_gmail_accounts,
    load_google_permissions,
    normalize_google_person_name,
    required_google_scopes,
)


FIXTURES = Path("tests/fixtures/permissions")


def test_load_google_permissions_missing_file():
    config = load_google_permissions("tests/fixtures/permissions/google_missing.yaml")
    assert config.version == 1
    assert config.gmail.enabled is False
    assert config.calendar.enabled is False


def test_load_google_permissions_direct_multi_account_shape():
    config = load_google_permissions(FIXTURES / "google_multi.yaml")
    gmail_accounts = list_gmail_accounts(config)
    calendar_accounts = list_calendar_accounts(config)

    assert len(gmail_accounts) == 2
    assert {a.account_key for a in gmail_accounts} == {"family_primary", "work"}
    assert len(calendar_accounts) == 1
    assert calendar_accounts[0].account_key == "family_primary"

    binding = find_google_calendar_binding(config, "natasha")
    assert binding is not None
    assert binding.account_key == "family_primary"

    account = find_google_calendar_account(config, "family_primary")
    assert account is not None
    assert account.account_email == "family@example.com"


def test_find_google_calendar_binding_handles_possessive_input():
    config = load_google_permissions(FIXTURES / "google_multi.yaml")
    binding = find_google_calendar_binding(config, "Natasha's")
    assert binding is not None
    assert binding.person_name == "Natasha"


def test_normalize_google_person_name_strips_possessive_and_punctuation():
    assert normalize_google_person_name(" Alex's? ") == "Alex"
    assert normalize_google_person_name("Natasha’s") == "Natasha"


def test_load_google_permissions_nested_shape():
    config = load_google_permissions(FIXTURES / "google_nested.yaml")
    assert config.gmail.enabled is True
    assert config.calendar.enabled is True


def test_google_permissions_resolve_env_tokens(monkeypatch):
    monkeypatch.setenv("JARVIS_GOOGLE_CLIENT_ID", "client-123")
    config = load_google_permissions(FIXTURES / "google_env_tokens.yaml")
    assert config.oauth.client_id == "client-123"


def test_required_google_scopes_from_enabled_services():
    config = load_google_permissions(FIXTURES / "google_nested.yaml")
    scopes = required_google_scopes(config)
    assert "https://www.googleapis.com/auth/gmail.readonly" in scopes
    assert "https://www.googleapis.com/auth/calendar.readonly" in scopes
