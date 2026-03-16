from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field


_ENV_TOKEN = re.compile(r"^\$\{([A-Z0-9_]+)\}$")


class DiscordPolicy(BaseModel):
    command_prefix: str | None = None
    require_prefix: bool | None = None
    allow_direct_messages: bool | None = None
    allowed_guild_ids: list[int] | None = None
    allowed_channel_ids: list[int] | None = None
    allowed_role_ids: list[int] | None = None
    allowed_user_ids: list[int] | None = None
    denied_user_ids: list[int] | None = None


class DiscordGuildPolicy(DiscordPolicy):
    guild_id: int
    guild_name: str | None = None


class DiscordPermissionsConfig(BaseModel):
    version: int = 1
    defaults: DiscordPolicy = Field(default_factory=DiscordPolicy)
    guilds: list[DiscordGuildPolicy] = Field(default_factory=list)


class ResolvedDiscordPolicy(BaseModel):
    command_prefix: str
    require_prefix: bool
    allow_direct_messages: bool
    allowed_guild_ids: set[int] = Field(default_factory=set)
    allowed_channel_ids: set[int] = Field(default_factory=set)
    allowed_role_ids: set[int] = Field(default_factory=set)
    allowed_user_ids: set[int] = Field(default_factory=set)
    denied_user_ids: set[int] = Field(default_factory=set)


class GoogleOAuthConfig(BaseModel):
    client_id: str = ""
    client_secret: str = ""
    client_credentials_file: str | None = None
    project_id: str | None = None
    redirect_uri: str = "http://localhost:8080/oauth2/callback"
    auth_uri: str = "https://accounts.google.com/o/oauth2/auth"
    token_uri: str = "https://oauth2.googleapis.com/token"
    token_store_path: str = "data/google_tokens.json"
    scopes: list[str] = Field(default_factory=list)


class GmailAccountPolicy(BaseModel):
    account_key: str
    account_email: str
    enabled: bool = True
    allowed_senders: list[str] = Field(default_factory=list)
    blocked_senders: list[str] = Field(default_factory=list)
    allowed_labels: list[str] = Field(default_factory=list)


class GmailPolicy(BaseModel):
    enabled: bool = False
    account_email: str | None = None
    allowed_senders: list[str] = Field(default_factory=list)
    blocked_senders: list[str] = Field(default_factory=list)
    allowed_labels: list[str] = Field(default_factory=list)
    accounts: list[GmailAccountPolicy] = Field(default_factory=list)


class GoogleCalendarBinding(BaseModel):
    person_name: str
    calendar_id: str
    account_email: str | None = None
    account_key: str | None = None


class GoogleCalendarAccountPolicy(BaseModel):
    account_key: str
    account_email: str
    enabled: bool = True
    default_timezone: str = "America/New_York"
    readable_calendar_ids: list[str] = Field(default_factory=list)
    writable_calendar_ids: list[str] = Field(default_factory=list)


class GoogleCalendarPolicy(BaseModel):
    enabled: bool = False
    account_email: str | None = None
    default_person_name: str | None = None
    default_timezone: str = "America/New_York"
    sync_window_days: int = 7
    people: list[GoogleCalendarBinding] = Field(default_factory=list)
    readable_calendar_ids: list[str] = Field(default_factory=list)
    writable_calendar_ids: list[str] = Field(default_factory=list)
    accounts: list[GoogleCalendarAccountPolicy] = Field(default_factory=list)


class GooglePermissionsConfig(BaseModel):
    version: int = 1
    oauth: GoogleOAuthConfig = Field(default_factory=GoogleOAuthConfig)
    gmail: GmailPolicy = Field(default_factory=GmailPolicy)
    calendar: GoogleCalendarPolicy = Field(default_factory=GoogleCalendarPolicy)


def normalize_google_person_name(value: str) -> str:
    normalized = re.sub(r"\s+", " ", str(value or "").strip())
    normalized = normalized.strip(" \"'`")
    normalized = re.sub(r"[.,!?;:]+$", "", normalized)
    normalized = re.sub(r"(?i)\s*['’]s$", "", normalized)
    normalized = re.sub(r"['’]+$", "", normalized)
    return normalized.strip()


def _resolve_env_tokens(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _resolve_env_tokens(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_resolve_env_tokens(v) for v in value]
    if isinstance(value, str):
        match = _ENV_TOKEN.match(value.strip())
        if match:
            return os.getenv(match.group(1), "")
    return value


def _pick(value: Any, fallback: Any) -> Any:
    return value if value is not None else fallback


def _pick_set(values: list[int] | None, fallback: list[int] | None) -> set[int]:
    selected = values if values is not None else (fallback if fallback is not None else [])
    return set(int(v) for v in selected)


def _load_yaml_mapping(path: str | Path, nested_key: str | None = None) -> dict[str, Any]:
    config_path = Path(path)
    if not config_path.exists():
        return {}

    raw = config_path.read_text(encoding="utf-8").strip()
    if not raw:
        return {}

    loaded = yaml.safe_load(raw) or {}
    loaded = _resolve_env_tokens(loaded)

    if (
        nested_key
        and isinstance(loaded, dict)
        and nested_key in loaded
        and isinstance(loaded[nested_key], dict)
    ):
        loaded = loaded[nested_key]

    if not isinstance(loaded, dict):
        raise ValueError(f"Permissions file must be a YAML mapping: {config_path}")

    return loaded


def load_discord_permissions(path: str | Path) -> DiscordPermissionsConfig:
    loaded = _load_yaml_mapping(path, nested_key="discord")
    if not loaded:
        return DiscordPermissionsConfig()

    return DiscordPermissionsConfig.model_validate(loaded)


def resolve_discord_policy(
    config: DiscordPermissionsConfig,
    guild_id: int | None,
    env_prefix: str = "!",
    env_channel_id: int | None = None,
) -> ResolvedDiscordPolicy:
    defaults = config.defaults
    guild = next((g for g in config.guilds if g.guild_id == guild_id), None)

    command_prefix = _pick(guild.command_prefix if guild else None, defaults.command_prefix)
    command_prefix = _pick(command_prefix, env_prefix or "!")

    require_prefix = _pick(guild.require_prefix if guild else None, defaults.require_prefix)
    if require_prefix is None:
        require_prefix = env_channel_id is None

    allow_direct_messages = _pick(
        guild.allow_direct_messages if guild else None,
        defaults.allow_direct_messages,
    )
    if allow_direct_messages is None:
        allow_direct_messages = False

    allowed_channel_ids = _pick_set(
        guild.allowed_channel_ids if guild else None,
        defaults.allowed_channel_ids,
    )
    if env_channel_id is not None and not allowed_channel_ids:
        allowed_channel_ids = {int(env_channel_id)}

    return ResolvedDiscordPolicy(
        command_prefix=command_prefix,
        require_prefix=bool(require_prefix),
        allow_direct_messages=bool(allow_direct_messages),
        allowed_guild_ids=_pick_set(
            guild.allowed_guild_ids if guild else None,
            defaults.allowed_guild_ids,
        ),
        allowed_channel_ids=allowed_channel_ids,
        allowed_role_ids=_pick_set(
            guild.allowed_role_ids if guild else None,
            defaults.allowed_role_ids,
        ),
        allowed_user_ids=_pick_set(
            guild.allowed_user_ids if guild else None,
            defaults.allowed_user_ids,
        ),
        denied_user_ids=_pick_set(
            guild.denied_user_ids if guild else None,
            defaults.denied_user_ids,
        ),
    )


def load_google_permissions(path: str | Path) -> GooglePermissionsConfig:
    loaded = _load_yaml_mapping(path, nested_key="google")
    if not loaded:
        return GooglePermissionsConfig()

    return GooglePermissionsConfig.model_validate(loaded)


def list_gmail_accounts(config: GooglePermissionsConfig) -> list[GmailAccountPolicy]:
    if config.gmail.accounts:
        return [account for account in config.gmail.accounts if account.enabled]

    if config.gmail.account_email:
        return [
            GmailAccountPolicy(
                account_key="default",
                account_email=config.gmail.account_email,
                enabled=config.gmail.enabled,
                allowed_senders=list(config.gmail.allowed_senders),
                blocked_senders=list(config.gmail.blocked_senders),
                allowed_labels=list(config.gmail.allowed_labels),
            )
        ]

    return []


def list_calendar_accounts(config: GooglePermissionsConfig) -> list[GoogleCalendarAccountPolicy]:
    if config.calendar.accounts:
        return [account for account in config.calendar.accounts if account.enabled]

    if config.calendar.account_email:
        return [
            GoogleCalendarAccountPolicy(
                account_key="default",
                account_email=config.calendar.account_email,
                enabled=config.calendar.enabled,
                default_timezone=config.calendar.default_timezone,
                readable_calendar_ids=list(config.calendar.readable_calendar_ids),
                writable_calendar_ids=list(config.calendar.writable_calendar_ids),
            )
        ]

    return []


def find_google_calendar_account(
    config: GooglePermissionsConfig,
    account_key: str,
) -> GoogleCalendarAccountPolicy | None:
    for account in list_calendar_accounts(config):
        if account.account_key.strip().lower() == account_key.strip().lower():
            return account
    return None


def find_google_calendar_binding(
    config: GooglePermissionsConfig,
    person_name: str,
) -> GoogleCalendarBinding | None:
    target = normalize_google_person_name(person_name).lower()
    if not target:
        return None
    for binding in config.calendar.people:
        candidate = normalize_google_person_name(binding.person_name).lower()
        if candidate == target:
            return binding
    return None


def required_google_scopes(config: GooglePermissionsConfig) -> list[str]:
    scopes = set(config.oauth.scopes)
    gmail_enabled = config.gmail.enabled or any(account.enabled for account in config.gmail.accounts)
    calendar_enabled = config.calendar.enabled or any(
        account.enabled for account in config.calendar.accounts
    )
    if gmail_enabled:
        scopes.add("https://www.googleapis.com/auth/gmail.readonly")
    if calendar_enabled:
        scopes.add("https://www.googleapis.com/auth/calendar.readonly")
    return sorted(scopes)
