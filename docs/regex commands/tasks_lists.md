# Tasks and Lists Regex Commands

This file documents Jarvis task/list command handling for text interfaces (Discord, voice text, API).

## Scope

- Lists persist in local SQLite.
- Regex parsing is attempted first.
- If regex fails, Jarvis throws the request to local Qwen as the last list fallback.

## Add One Item

Formats:

```text
add <item> to <list_name>
put <item> in <list_name>
```

Examples:

```text
add milk to groceries
put batteries in hardware
```

Behavior:

- Creates the list if it does not exist.
- Adds one open item.

## Mark Item Done

Formats:

```text
mark <item> as done in <list_name>
mark <item> as complete in <list_name>
```

Examples:

```text
mark finish taxes as done in to-do
mark milk as complete in groceries
```

Behavior:

- Marks matching item(s) as `done`.
- Persists `status` and completion timestamp in SQLite.

## Reopen Item

Formats:

```text
undo <item> in <list_name>
reopen <item> in <list_name>
mark <item> as open in <list_name>
```

Examples:

```text
undo finish taxes in to-do
mark milk as open in groceries
```

Behavior:

- Sets item status back to `open`.
- Clears completion timestamp.

## Clear List

Formats:

```text
clear <list_name>
empty <list_name>
clear done items from <list_name>
clear open items from <list_name>
```

Examples:

```text
clear groceries
clear done items from to-do
```

Behavior:

- Deletes items from a list.
- Optional status filter supports clearing only `open` or only `done` items.

## Delete Entire List

Formats:

```text
delete list <list_name>
remove list <list_name>
drop list <list_name>
delete <list_name> list
```

Examples:

```text
delete list to-do
remove list groceries
drop hardware list
```

Behavior:

- Deletes the list record itself.
- Deletes all items inside that list.

## Remove One Item

Formats:

```text
remove <item> from <list_name>
delete <item> from <list_name>
```

Examples:

```text
remove finish taxes from to-do
delete milk from groceries
```

Behavior:

- Removes matching items from the selected list (case-insensitive exact match).
- If item or list is missing, Jarvis asks a follow-up question.

## Show a List

Formats:

```text
show <list_name>
get <list_name>
display <list_name>
get list <list_name>
show <list_name> list
```

Examples:

```text
show groceries
get list hardware
display to-do list
```

Behavior:

- Returns all items for the selected list.
- Name matching is tolerant of `<name>` and `<name> list`.
  - Example: `show to-do list` can return items stored under `to-do` or `to-do list`.

## Natural Language List Creation (Qwen Fallback)

Examples:

```text
make a to-do list for me with the following items:
-finish taxes
-POA late fee
-quest diagnostics
```

```text
make a list with these items: finish taxes, POA late fee, quest diagnostics
```

Behavior:

- If regex mapping fails, Jarvis calls local Qwen to extract:
  - `intent` (`list_add`, `list_get`, `list_remove`, `list_mark_complete`, `list_mark_open`, `list_clear`, `list_delete`)
  - `list_name`
  - `item_text` and/or `items`
- Multi-item adds are processed as a batch.
- If list name is missing, Jarvis asks a follow-up:
  - `Which list should I add them to?`

## Follow-up and Cancel

- If Jarvis asks for missing list details, reply with only that detail.
- Follow-up state is kept for list commands (add/remove/mark/open/clear/show/delete) in Discord and voice.
- Type `cancel` (or `exit` / `stop`) to clear follow-up context.
