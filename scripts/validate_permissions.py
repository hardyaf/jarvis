import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import settings
from app.services.permissions.service import (
    list_calendar_accounts,
    list_gmail_accounts,
    load_discord_permissions,
    load_google_permissions,
    required_google_scopes,
    resolve_discord_policy,
)


def main() -> None:
    discord_config = load_discord_permissions(settings.discord_permissions_path)
    default_discord_policy = resolve_discord_policy(
        config=discord_config,
        guild_id=None,
        env_prefix=settings.discord_command_prefix,
        env_channel_id=settings.discord_command_channel_id,
    )

    google_config = load_google_permissions(settings.google_permissions_path)
    gmail_accounts = list_gmail_accounts(google_config)
    calendar_accounts = list_calendar_accounts(google_config)
    scopes = required_google_scopes(google_config)

    print("Permissions validation summary")
    print(f"- Discord file: {settings.discord_permissions_path}")
    print(f"- Discord guild rules: {len(discord_config.guilds)}")
    print(f"- Discord prefix: {default_discord_policy.command_prefix}")
    print(f"- Google file: {settings.google_permissions_path}")
    print(f"- Gmail accounts: {len(gmail_accounts)}")
    print(f"- Calendar accounts: {len(calendar_accounts)}")
    print(f"- Required Google scopes: {len(scopes)}")
    for scope in scopes:
        print(f"  - {scope}")


if __name__ == "__main__":
    main()
