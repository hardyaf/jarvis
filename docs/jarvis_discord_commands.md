# Jarvis Discord Commands

This file documents the commands currently supported in the Jarvis Discord channel.

## Notes

- Commands can be prefixed (`!`) or unprefixed depending on `permissions/discord_permissions.yaml`.
- Command matching is case-insensitive.
- `calendar` and `calandar` spellings are both accepted.
- Calendar reads are live from Google Calendar when available.
- Lists persist in local SQLite. Calendar/email content is not persisted by default.
- Future always-on mode can add a daily calendar cache refresh for outage fallback.
- If required details are missing, Jarvis will ask follow-up questions instead of failing.
- During follow-up prompts, you can type `cancel` (or `exit`/`stop`) to clear the loop.
- Optional local NLU fallback can reinterpret fuzzy calendar phrasing when rule parsing is incomplete.

## List Commands

### Add item to a list

Format:

```text
add <item> to <list_name>
```

Examples:

```text
add milk to groceries
add batteries to hardware
```

Behavior:

- Creates the list automatically if it does not exist.
- Adds a new open list item.

### Show list items

Formats:

```text
show <list_name>
get <list_name>
get list <list_name>
```

Examples:

```text
show groceries
get list hardware
```

Behavior:

- Returns all current items for the selected list.

## Calendar Commands

### View daily calendar

Format:

```text
view daily calendar
view daily calendar for <person_name>
view <person_name> daily calendar
view <person_name> calendar
```

Examples:

```text
view daily calendar
view daily calendar for Alex
view Alex daily calendar
view Alex calendar
```

Behavior:

- Shows events for the next 24 hours from live Google Calendar data.
- If no person is provided, Jarvis shows all named calendars from `calendar.people`.
- `view <person_name> calendar` defaults to a weekly view.
- Time output is human-readable, for example `20-Mar-2026 7:30pm-9:00pm`.

### View weekly calendar

Format:

```text
view weekly calendar
view weekly calendar for <person_name>
view <person_name> weekly calendar
```

Examples:

```text
view weekly calendar
view weekly calendar for Natasha
view Natasha weekly calendar
```

Behavior:

- Shows events for the next 7 days from live Google Calendar data.

### Add calendar event (Google Calendar)

Format:

```text
add calendar event title: <title>; subject: <subject>; invitees: <email1,email2>; start: <YYYY-MM-DD HH:MM>; end: <optional YYYY-MM-DD HH:MM>; person: <person_name>
```

Alternative format:

```text
add calendar event with title <title>, subject <subject>, invitees <email1,email2>, start <YYYY-MM-DD HH:MM>, end <optional YYYY-MM-DD HH:MM>, person <person_name>
```

Examples:

```text
add calendar event title: Sprint Sync; subject: Weekly project check-in; invitees: hardyaf@gmail.com; start: 2026-03-20 14:00; end: 2026-03-20 15:00
add calendar event title: Family Dinner; subject: Plan weekend meals; invitees: terpstra.nj@gmail.com,hardyaf@gmail.com; start: 2026-03-21 18:30; person: Alex
```

Behavior:

- Creates a Google Calendar event and sends invites to attendees.
- `start` date/time is required.
- `person` (calendar owner) is required. If omitted, Jarvis asks which calendar to use.
- `end` is optional. If omitted, Jarvis uses a one-hour duration.
- `invitees` accepts comma-separated emails and configured calendar person names (for example `Alex`, `Natasha`, `Natasha calendar`).
- Date/time accepts multiple formats, including:
  - `2026-03-20 14:30`
  - `2026-03-17 7pm`
  - `20-Mar-2026 7:30pm`
  - `tomorrow at 6pm`
  - `this week wednesday at 6pm`
- If a time is ambiguous (for example `tomorrow at 6`), Jarvis asks whether you mean AM or PM.
- If you provide time without timezone, Jarvis interprets it in `calendar.default_timezone` from `permissions/google_permissions.yaml`.
- Created events are written to Google Calendar only.

## Help

Formats:

```text
help
commands
```

Behavior:

- Returns a compact list of command examples in Discord.
