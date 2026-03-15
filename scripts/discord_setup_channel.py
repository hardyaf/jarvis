import argparse
import asyncio
import sys
from pathlib import Path

import discord
import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import settings  # noqa: E402


def _normalize(text: str) -> str:
    return text.strip().lower()


def _find_guild(guilds: list[discord.Guild], guild_hint: str) -> discord.Guild | None:
    hint = _normalize(guild_hint)

    exact = [g for g in guilds if _normalize(g.name) == hint]
    if exact:
        return exact[0]

    contains = [g for g in guilds if hint in _normalize(g.name)]
    if contains:
        return contains[0]

    return None


def _find_channel(guild: discord.Guild, channel_hint: str) -> discord.TextChannel | None:
    hint = _normalize(channel_hint)
    channels = [c for c in guild.channels if isinstance(c, discord.TextChannel)]

    exact = [c for c in channels if _normalize(c.name) == hint]
    if exact:
        return exact[0]

    contains = [c for c in channels if hint in _normalize(c.name)]
    if contains:
        return contains[0]

    return None


def _load_yaml(path: Path) -> dict:
    if not path.exists():
        return {}
    raw = path.read_text(encoding="utf-8").strip()
    if not raw:
        return {}
    loaded = yaml.safe_load(raw) or {}
    if not isinstance(loaded, dict):
        raise ValueError(f"YAML root must be a mapping: {path}")
    return loaded


def _write_yaml(path: Path, content: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    dumped = yaml.safe_dump(content, sort_keys=False, allow_unicode=False)
    path.write_text(dumped, encoding="utf-8")


def _upsert_permissions_guild(
    permissions_path: Path,
    guild_id: int,
    guild_name: str,
    channel_id: int,
) -> None:
    data = _load_yaml(permissions_path)
    data.setdefault("version", 1)
    data.setdefault(
        "defaults",
        {
            "command_prefix": "!",
            "require_prefix": False,
            "allow_direct_messages": False,
            "allowed_guild_ids": [],
            "allowed_channel_ids": [],
            "allowed_role_ids": [],
            "allowed_user_ids": [],
            "denied_user_ids": [],
        },
    )
    guilds = data.setdefault("guilds", [])
    if not isinstance(guilds, list):
        raise ValueError("discord_permissions.yaml: `guilds` must be a list")

    defaults = data.get("defaults", {})
    allowed_guild_ids = defaults.get("allowed_guild_ids", [])
    if not isinstance(allowed_guild_ids, list):
        raise ValueError("discord_permissions.yaml: `defaults.allowed_guild_ids` must be a list")
    guild_ids = {int(x) for x in allowed_guild_ids}
    guild_ids.add(int(guild_id))
    defaults["allowed_guild_ids"] = sorted(guild_ids)

    match = None
    for entry in guilds:
        if not isinstance(entry, dict):
            continue
        if int(entry.get("guild_id", -1)) == int(guild_id):
            match = entry
            break

    if match is None:
        match = {
            "guild_id": int(guild_id),
            "guild_name": guild_name,
            "require_prefix": False,
            "allowed_channel_ids": [int(channel_id)],
            "allowed_role_ids": [],
            "allowed_user_ids": [],
            "denied_user_ids": [],
        }
        guilds.append(match)
    else:
        match["guild_id"] = int(guild_id)
        match["guild_name"] = guild_name
        match["allowed_channel_ids"] = [int(channel_id)]
        match.setdefault("require_prefix", False)
        match.setdefault("allowed_role_ids", [])
        match.setdefault("allowed_user_ids", [])
        match.setdefault("denied_user_ids", [])

    _write_yaml(permissions_path, data)


async def setup_discord_channel(
    token: str,
    guild_hint: str,
    channel_hint: str,
    permissions_path: Path,
    write: bool,
    message: str | None,
) -> int:
    intents = discord.Intents.none()
    intents.guilds = True

    client = discord.Client(intents=intents)
    status_code = 0

    @client.event
    async def on_ready():
        nonlocal status_code
        guild = _find_guild(list(client.guilds), guild_hint)
        if guild is None:
            print(f"Could not find a guild matching '{guild_hint}'.")
            print("Available guilds:")
            for g in client.guilds:
                print(f"- {g.name} ({g.id})")
            status_code = 2
            await client.close()
            return

        channel = _find_channel(guild, channel_hint)
        if channel is None:
            print(f"Found guild: {guild.name} ({guild.id})")
            print(f"Could not find a text channel matching '{channel_hint}'.")
            print("Available text channels:")
            for c in guild.channels:
                if isinstance(c, discord.TextChannel):
                    print(f"- #{c.name} ({c.id})")
            status_code = 3
            await client.close()
            return

        print(f"Matched guild: {guild.name} ({guild.id})")
        print(f"Matched channel: #{channel.name} ({channel.id})")

        if write:
            _upsert_permissions_guild(
                permissions_path=permissions_path,
                guild_id=guild.id,
                guild_name=guild.name,
                channel_id=channel.id,
            )
            print(f"Updated {permissions_path} with guild/channel IDs.")

        if message:
            await channel.send(message)
            print(f"Sent message to #{channel.name}: {message}")

        await client.close()

    try:
        await client.start(token)
    except discord.LoginFailure:
        print("Discord token is invalid.")
        return 4
    except Exception as exc:
        print(f"Discord setup failed: {exc}")
        return 1

    return status_code


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Discover a Discord guild/channel and optionally write IDs to permissions YAML.",
    )
    parser.add_argument("--guild", required=True, help="Guild name (or partial match).")
    parser.add_argument("--channel", default="jarvis", help="Text channel name (or partial match).")
    parser.add_argument(
        "--permissions-path",
        default=settings.discord_permissions_path,
        help="Path to discord_permissions.yaml",
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="Write discovered guild/channel IDs to discord_permissions.yaml",
    )
    parser.add_argument(
        "--message",
        default=None,
        help="Optional message to send to the matched channel.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    token = settings.discord_bot_token
    if not token:
        print("DISCORD_BOT_TOKEN is empty. Add it to .env first.")
        return 5

    return asyncio.run(
        setup_discord_channel(
            token=token,
            guild_hint=args.guild,
            channel_hint=args.channel,
            permissions_path=Path(args.permissions_path),
            write=args.write,
            message=args.message,
        )
    )


if __name__ == "__main__":
    raise SystemExit(main())
