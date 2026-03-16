import logging
import re
import time
from pathlib import Path

import discord
from discord.ext import commands

from app.config import settings
from app.core.router import route_request
from app.db.connection import init_db
from app.providers.provider_registry import get_provider
from app.services.permissions.service import (
    ResolvedDiscordPolicy,
    load_discord_permissions,
    resolve_discord_policy,
)
from app.services.runtime.process_guard import InstanceLock
from app.schemas.api import AskRequest


logger = logging.getLogger(__name__)
_PENDING_TTL_SECONDS = 15 * 60
_PENDING_COMMANDS: dict[tuple[int, int], dict] = {}


def _extract_command_text(raw_content: str, prefix: str, allow_unprefixed: bool) -> str | None:
    content = raw_content.strip()
    if not content:
        return None

    if prefix and content.startswith(prefix):
        command_text = content[len(prefix) :].strip()
        return command_text or None

    if allow_unprefixed:
        return content

    return None


def _is_cancel_command(text: str) -> bool:
    normalized = text.strip().lower()
    return normalized in {"cancel", "exit", "stop", "never mind", "nevermind", "abort", "quit"}


def _looks_like_new_command(text: str) -> bool:
    return bool(
        re.match(
            r"^(add|remove|delete|mark|undo|reopen|clear|empty|show|get|view|help|commands)\b",
            text.strip(),
            flags=re.IGNORECASE,
        )
    )


def _is_message_allowed(message: discord.Message, policy: ResolvedDiscordPolicy) -> bool:
    if message.guild is None and not policy.allow_direct_messages:
        return False

    if (
        message.guild is not None
        and policy.allowed_guild_ids
        and int(message.guild.id) not in policy.allowed_guild_ids
    ):
        return False

    author_id = int(message.author.id)
    if author_id in policy.denied_user_ids:
        return False

    if policy.allowed_channel_ids and int(message.channel.id) not in policy.allowed_channel_ids:
        return False

    author_role_ids = {
        int(role.id)
        for role in getattr(message.author, "roles", [])
        if getattr(role, "id", None) is not None
    }

    if policy.allowed_user_ids and author_id not in policy.allowed_user_ids:
        if not policy.allowed_role_ids:
            return False
        if not author_role_ids.intersection(policy.allowed_role_ids):
            return False

    if not policy.allowed_user_ids and policy.allowed_role_ids:
        if not author_role_ids.intersection(policy.allowed_role_ids):
            return False

    return True


def _list_items_text(result: dict) -> str:
    list_name = result.get("list_name", "list")
    items = result.get("items", [])

    if not items:
        return f"**{list_name}** is empty."

    lines: list[str] = []
    for idx, item in enumerate(items, start=1):
        item_text = item.get("item_text", "").strip() or "(blank)"
        quantity = item.get("quantity")
        suffix = f" ({quantity})" if quantity else ""
        status = str(item.get("status") or "open").strip().lower()
        status_suffix = " [done]" if status == "done" else ""
        lines.append(f"{idx}. {item_text}{suffix}{status_suffix}")

    body = "\n".join(lines)
    # Discord max message length is 2000 characters.
    if len(body) > 1800:
        body = body[:1800].rstrip() + "\n..."

    return f"**{list_name}**\n{body}"


def _format_milestone_help(prefix: str, allow_unprefixed: bool) -> str:
    command_hint = (
        "You can type commands directly in this channel."
        if allow_unprefixed
        else f"Use `{prefix}` before commands."
    )
    return (
        "Jarvis supports list and calendar commands.\n"
        f"{command_hint}\n"
        f"- `{prefix}add milk to groceries`\n"
        f"- `{prefix}remove milk from groceries`\n"
        f"- `{prefix}mark milk as done in groceries`\n"
        f"- `{prefix}undo milk in groceries`\n"
        f"- `{prefix}clear groceries`\n"
        f"- `{prefix}delete list groceries`\n"
        f"- `{prefix}show groceries`\n"
        f"- `{prefix}get list groceries`\n"
        f"- `{prefix}view daily calendar`\n"
        f"- `{prefix}view weekly calendar`\n"
        f"- `{prefix}view alex calendar`\n"
        f"- `{prefix}view natasha daily calendar`\n"
        f"- `cancel` (exit a follow-up question loop)\n"
        f"- `{prefix}add calendar event title: Team Sync; subject: Project update; invitees: alex@email.com; start: 2026-03-20 14:00; end: 2026-03-20 15:00`"
        "\n"
    )


def _format_router_result(command_text: str, routed: dict, prefix: str, allow_unprefixed: bool) -> str:
    tool = routed.get("tool")
    result = routed.get("result", {})

    if isinstance(result, dict) and result.get("status") == "needs_input":
        message = result.get("message", "I need a little more information.")
        question = result.get("question")
        if question:
            return f"Received: `{command_text}`\n{message}\n{question}\nType `cancel` to stop."
        return f"Received: `{command_text}`\n{message}"

    if tool == "lists.add_list_item":
        item_text = result.get("item_text", "")
        list_name = result.get("list_name", "list")
        quantity = result.get("quantity")
        quantity_suffix = f" ({quantity})" if quantity else ""
        return (
            f"Received: `{command_text}`\n"
            f"Added `{item_text}`{quantity_suffix} to **{list_name}**."
        )

    if tool == "lists.add_list_items_batch":
        list_name = result.get("list_name", "list")
        items = result.get("items") or []
        count = int(result.get("count", len(items)))
        preview = ", ".join(f"`{str(item).strip()}`" for item in items[:5] if str(item).strip())
        if count > 5:
            preview = f"{preview}, ..."
        details = f"\nAdded {preview}" if preview else ""
        return (
            f"Received: `{command_text}`\n"
            f"Added {count} item(s) to **{list_name}**.{details}"
        )

    if tool == "lists.get_list_items":
        return f"Received: `{command_text}`\n{_list_items_text(result)}"

    if tool == "lists.remove_list_item":
        list_name = result.get("list_name", "list")
        item_text = result.get("item_text", "").strip() or "item"
        removed_count = int(result.get("removed_count", 0))
        if removed_count > 0:
            return (
                f"Received: `{command_text}`\n"
                f"Removed `{item_text}` from **{list_name}** ({removed_count} item(s))."
            )
        return (
            f"Received: `{command_text}`\n"
            f"I couldn't find `{item_text}` in **{list_name}**."
        )

    if tool == "lists.mark_list_item_complete":
        list_name = result.get("list_name", "list")
        item_text = result.get("item_text", "").strip() or "item"
        matched_count = int(result.get("matched_count", 0))
        updated_count = int(result.get("updated_count", 0))
        if matched_count <= 0:
            return f"Received: `{command_text}`\nI couldn't find `{item_text}` in **{list_name}**."
        if updated_count <= 0:
            return f"Received: `{command_text}`\n`{item_text}` is already marked done in **{list_name}**."
        return (
            f"Received: `{command_text}`\n"
            f"Marked `{item_text}` as done in **{list_name}** ({updated_count} item(s))."
        )

    if tool == "lists.mark_list_item_open":
        list_name = result.get("list_name", "list")
        item_text = result.get("item_text", "").strip() or "item"
        matched_count = int(result.get("matched_count", 0))
        updated_count = int(result.get("updated_count", 0))
        if matched_count <= 0:
            return f"Received: `{command_text}`\nI couldn't find `{item_text}` in **{list_name}**."
        if updated_count <= 0:
            return f"Received: `{command_text}`\n`{item_text}` is already open in **{list_name}**."
        return (
            f"Received: `{command_text}`\n"
            f"Marked `{item_text}` as open in **{list_name}** ({updated_count} item(s))."
        )

    if tool == "lists.clear_list_items":
        list_name = result.get("list_name", "list")
        removed_count = int(result.get("removed_count", 0))
        filter_status = str(result.get("filter_status") or "").strip().lower()
        if filter_status in {"open", "done"}:
            scope = f"{filter_status} item(s)"
        else:
            scope = "item(s)"
        return (
            f"Received: `{command_text}`\n"
            f"Cleared {removed_count} {scope} from **{list_name}**."
        )

    if tool == "lists.delete_list":
        list_name = result.get("list_name", "list")
        status = str(result.get("status") or "").strip().lower()
        removed_item_count = int(result.get("removed_item_count", 0))
        if status == "not_found":
            return f"Received: `{command_text}`\nI couldn't find a list named **{list_name}**."
        return (
            f"Received: `{command_text}`\n"
            f"Deleted **{list_name}** and removed {removed_item_count} item(s)."
        )

    if tool == "calendar.get_calendar_view":
        return f"Received: `{command_text}`\n{result.get('summary', 'No calendar data found.')}"

    if tool == "calendar.get_calendar_summary":
        return f"Received: `{command_text}`\n{result}"

    if tool == "calendar.add_calendar_event":
        if result.get("status") == "error" or result.get("error"):
            return f"Received: `{command_text}`\nCalendar event failed: {result.get('error') or result.get('message')}"
        return (
            f"Received: `{command_text}`\n"
            f"Created calendar event **{result.get('title', '(untitled)')}** "
            f"for **{result.get('person_name', 'unknown')}** with "
            f"{len(result.get('invitees', []))} invitee(s)."
        )

    return f"Received: `{command_text}`\n{_format_milestone_help(prefix, allow_unprefixed)}"


def build_bot() -> commands.Bot:
    intents = discord.Intents.default()
    intents.message_content = True

    permissions_config = load_discord_permissions(settings.discord_permissions_path)
    default_policy = resolve_discord_policy(
        config=permissions_config,
        guild_id=None,
        env_prefix=settings.discord_command_prefix,
        env_channel_id=settings.discord_command_channel_id,
    )
    provider = get_provider(settings.model_provider)

    bot = commands.Bot(
        command_prefix=default_policy.command_prefix,
        intents=intents,
        help_command=None,
    )

    @bot.event
    async def on_ready():
        logger.info("Discord bot connected as %s", bot.user)

    @bot.event
    async def on_message(message: discord.Message):
        if message.author.bot:
            return

        guild_id = message.guild.id if message.guild else None
        policy = resolve_discord_policy(
            config=permissions_config,
            guild_id=guild_id,
            env_prefix=settings.discord_command_prefix,
            env_channel_id=settings.discord_command_channel_id,
        )

        if not _is_message_allowed(message, policy):
            return

        command_text = _extract_command_text(
            raw_content=message.content,
            prefix=policy.command_prefix,
            allow_unprefixed=not policy.require_prefix,
        )
        if not command_text:
            return

        pending_key = (int(message.author.id), int(message.channel.id))
        pending = _PENDING_COMMANDS.get(pending_key)
        if pending and float(pending.get("expires_at", 0)) <= time.time():
            _PENDING_COMMANDS.pop(pending_key, None)
            pending = None

        if _is_cancel_command(command_text):
            if pending:
                _PENDING_COMMANDS.pop(pending_key, None)
                await message.channel.send("Canceled the current follow-up flow.")
            else:
                await message.channel.send("No active follow-up flow to cancel.")
            return

        if command_text.lower() in {"help", "commands"}:
            await message.channel.send(
                _format_milestone_help(
                    policy.command_prefix,
                    not policy.require_prefix,
                )
            )
            return

        request_context = None
        if pending:
            if _looks_like_new_command(command_text):
                _PENDING_COMMANDS.pop(pending_key, None)
                pending = None
            else:
                request_context = {
                    "pending_action": pending.get("pending_action"),
                    "collected": pending.get("collected", {}),
                    "missing_fields": pending.get("missing_fields", []),
                    "ambiguous_time_field": pending.get("ambiguous_time_field"),
                    "ambiguous_time_value": pending.get("ambiguous_time_value"),
                }

        try:
            routed = route_request(
                payload=AskRequest(text=command_text, task_type="retrieval", context=request_context),
                provider=provider,
            )
            routed_result = routed.get("result")
            if (
                isinstance(routed_result, dict)
                and routed_result.get("status") == "needs_input"
                and routed_result.get("pending_action")
            ):
                _PENDING_COMMANDS[pending_key] = {
                    "pending_action": routed_result.get("pending_action"),
                    "collected": routed_result.get("collected", {}),
                    "missing_fields": routed_result.get("missing_fields", []),
                    "ambiguous_time_field": routed_result.get("ambiguous_time_field"),
                    "ambiguous_time_value": routed_result.get("ambiguous_time_value"),
                    "expires_at": time.time() + _PENDING_TTL_SECONDS,
                }
            else:
                _PENDING_COMMANDS.pop(pending_key, None)

            await message.channel.send(
                _format_router_result(
                    command_text,
                    routed,
                    policy.command_prefix,
                    not policy.require_prefix,
                )
            )
        except Exception:
            logger.exception("Failed to process Discord command")
            await message.channel.send("I hit an error while processing that command.")

    return bot


def run_discord_bot() -> None:
    if not settings.discord_enabled:
        raise RuntimeError("DISCORD_ENABLED must be true to run the Discord bot.")
    if not settings.discord_bot_token:
        raise RuntimeError("DISCORD_BOT_TOKEN is required to run the Discord bot.")

    runtime_dir = Path(settings.database_path).expanduser()
    if not runtime_dir.is_absolute():
        runtime_dir = (Path.cwd() / runtime_dir).resolve()
    runtime_dir = runtime_dir.parent / "runtime"

    bot_lock = InstanceLock(name="jarvis_discord_bot", runtime_dir=runtime_dir)
    acquired, message = bot_lock.acquire()
    if not acquired:
        raise RuntimeError(message or "Discord bot instance already running.")

    try:
        init_db()
        bot = build_bot()
        bot.run(settings.discord_bot_token)
    finally:
        bot_lock.release()
