import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.services.google.calendar_sync import sync_google_calendar_events


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read Google Calendar events live and print a summary."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Compatibility flag (always live-read; no DB writes performed).",
    )
    parser.add_argument(
        "--person",
        action="append",
        default=[],
        help="Filter to one or more person_name bindings from permissions/google_permissions.yaml.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    result = sync_google_calendar_events(
        dry_run=args.dry_run,
        person_names=args.person or None,
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
