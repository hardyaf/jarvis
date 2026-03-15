from types import SimpleNamespace

from app.services.discord.bot import _is_message_allowed
from app.services.permissions.service import ResolvedDiscordPolicy


def _message(*, user_id: int, channel_id: int, guild_id: int | None, role_ids: list[int]):
    roles = [SimpleNamespace(id=role_id) for role_id in role_ids]
    author = SimpleNamespace(id=user_id, roles=roles)
    guild = SimpleNamespace(id=guild_id) if guild_id is not None else None
    channel = SimpleNamespace(id=channel_id)
    return SimpleNamespace(author=author, guild=guild, channel=channel)


def test_message_denied_when_channel_not_allowed():
    policy = ResolvedDiscordPolicy(
        command_prefix="!",
        require_prefix=True,
        allow_direct_messages=False,
        allowed_channel_ids={10},
        allowed_role_ids=set(),
        allowed_user_ids=set(),
        denied_user_ids=set(),
    )
    message = _message(user_id=1, channel_id=99, guild_id=123, role_ids=[])
    assert _is_message_allowed(message, policy) is False


def test_message_allowed_by_role():
    policy = ResolvedDiscordPolicy(
        command_prefix="!",
        require_prefix=True,
        allow_direct_messages=False,
        allowed_channel_ids={10},
        allowed_role_ids={7},
        allowed_user_ids=set(),
        denied_user_ids=set(),
    )
    message = _message(user_id=1, channel_id=10, guild_id=123, role_ids=[7])
    assert _is_message_allowed(message, policy) is True


def test_message_denied_when_guild_not_allowed():
    policy = ResolvedDiscordPolicy(
        command_prefix="!",
        require_prefix=True,
        allow_direct_messages=False,
        allowed_guild_ids={948},
        allowed_channel_ids={10},
        allowed_role_ids=set(),
        allowed_user_ids=set(),
        denied_user_ids=set(),
    )
    message = _message(user_id=1, channel_id=10, guild_id=123, role_ids=[])
    assert _is_message_allowed(message, policy) is False
