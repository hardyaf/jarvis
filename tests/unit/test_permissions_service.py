from pathlib import Path

from app.services.permissions.service import load_discord_permissions, resolve_discord_policy


FIXTURES = Path("tests/fixtures/permissions")


def test_load_discord_permissions_missing_file():
    config = load_discord_permissions("tests/fixtures/permissions/does_not_exist.yaml")
    assert config.version == 1
    assert config.guilds == []


def test_resolve_discord_policy_with_guild_overrides():
    config = load_discord_permissions(FIXTURES / "discord_overrides.yaml")
    guild_policy = resolve_discord_policy(config, guild_id=1, env_prefix="!", env_channel_id=None)
    other_policy = resolve_discord_policy(config, guild_id=999, env_prefix="!", env_channel_id=None)

    assert guild_policy.command_prefix == "$"
    assert guild_policy.require_prefix is False
    assert guild_policy.allowed_guild_ids == {1}
    assert guild_policy.allowed_channel_ids == {200}

    assert other_policy.command_prefix == "!"
    assert other_policy.require_prefix is True
    assert other_policy.allowed_guild_ids == {1000}
    assert other_policy.allowed_channel_ids == {100}


def test_resolve_discord_policy_uses_env_fallback_channel():
    config = load_discord_permissions("permissions/does_not_exist.yaml")
    policy = resolve_discord_policy(config, guild_id=None, env_prefix="!", env_channel_id=555)

    assert policy.allowed_channel_ids == {555}
    assert policy.require_prefix is False


def test_load_discord_permissions_supports_nested_discord_shape():
    config = load_discord_permissions(FIXTURES / "discord_nested.yaml")
    policy = resolve_discord_policy(config, guild_id=None, env_prefix="!", env_channel_id=None)
    assert policy.command_prefix == "%"


def test_load_discord_permissions_resolves_env_tokens(monkeypatch):
    monkeypatch.setenv("JARVIS_DISCORD_PREFIX", "#")
    config = load_discord_permissions(FIXTURES / "discord_env_token.yaml")
    policy = resolve_discord_policy(config, guild_id=None, env_prefix="!", env_channel_id=None)
    assert policy.command_prefix == "#"
