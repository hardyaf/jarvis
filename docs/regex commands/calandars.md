# Calandars Regex Commands

This file documents Jarvis calendar command handling for text interfaces (Discord, voice text, API).

## Scope

- Calendar reads and writes are live against Google Calendar.
- Calendar/email content is not persisted in local SQLite by default.
- Regex parsing is attempted first.
- If regex extraction is incomplete, Jarvis uses local Qwen fallback.

## View Calendar

Formats:

```text
view daily calendar
view weekly calendar
view daily calendar for <person_name>
view weekly calendar for <person_name>
view <person_name> daily calendar
view <person_name> weekly calendar
view <person_name> calendar
view <person_name> calendar for the week
display <person_name> calendar for the week
```

Examples:

```text
view weekly calendar
view weekly calendar for Alex
view Alex calendar
display Alex's calendar for the week
```

Behavior:

- `view <person_name> calendar` defaults to weekly.
- If no person is provided, Jarvis can show all configured named calendars.
- Time output is human-readable (for example `20-Mar-2026 7:30pm-9:00pm (Friday)`).

## Add Calendar Event

Formats:

```text
add calendar event title: <title>; subject: <subject>; invitees: <email1,email2>; start: <datetime>; end: <optional datetime>; person: <person_name>
```

```text
add calendar event with title <title>, subject <subject>, invitees <email1,email2>, start <datetime>, end <optional datetime>, person <person_name>
```

Behavior:

- Required: `title`, `subject`, `invitees`, `start`, `person`.
- Optional: `end` (defaults to one hour after start).
- Invitees accept configured names (for example `Alex`, `Natasha`) or emails.
- Date/time formats accepted include:
  - `2026-03-20 14:30`
  - `2026-03-17 7pm`
  - `20-Mar-2026 7:30pm`
  - `tomorrow at 6pm`
  - `this week wednesday at 6pm`
- If ambiguous, Jarvis asks follow-up questions (for example AM/PM).
- End-time follow-up accepts natural language:
  - duration (`1 hour`, `90 minutes`)
  - time-only (`7pm`)
  - full datetime

## Follow-up and Cancel

- If event details are missing, Jarvis keeps prompting until complete.
- Type `cancel` (or `exit` / `stop`) to clear follow-up context.
