import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.services.discord.bot import run_discord_bot


if __name__ == "__main__":
    run_discord_bot()
