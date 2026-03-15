# Jarvis SQLite Database Structure

## Design goals

The phase 1 database should:
- stay simple
- support lists, recipes, optional calendar cache, devices, and logging
- preserve enough structure for phase 2 reuse
- avoid overengineering

SQLite is fine for phase 1 and likely for phase 2 as well.

Current policy:
- lists persist in SQLite
- calendar/email are live-read from providers by default
- calendar cache tables are reserved for future always-on offline fallback mode

---

# High-level schema overview

Core domains:
- people and profiles
- lists and list items
- recipes and recipe ingredients
- devices and device targets
- provider settings and routing rules
- optional calendar event cache (offline fallback)
- conversation / command logs
- notifications and reminders
- permissions

---

# Table list

## 1. people
Stores household members and known users.

Suggested columns:
- id INTEGER PRIMARY KEY
- display_name TEXT NOT NULL
- role TEXT NOT NULL
- profile_type TEXT NOT NULL
- is_active INTEGER NOT NULL DEFAULT 1
- created_at TEXT NOT NULL
- updated_at TEXT NOT NULL

Examples:
- Natasha
- Alex
- Theo
- Annabelle

## 2. profiles
Stores behavioral settings per person.

Suggested columns:
- id INTEGER PRIMARY KEY
- person_id INTEGER NOT NULL
- response_style TEXT
- homework_mode TEXT
- bedtime_mode INTEGER NOT NULL DEFAULT 0
- allow_direct_answers INTEGER NOT NULL DEFAULT 1
- cloud_allowed INTEGER NOT NULL DEFAULT 0
- notes TEXT
- created_at TEXT NOT NULL
- updated_at TEXT NOT NULL

Foreign key:
- person_id -> people.id

---

## 3. lists
Named lists like groceries, hardware, packing, etc.

Suggested columns:
- id INTEGER PRIMARY KEY
- name TEXT NOT NULL
- owner_person_id INTEGER
- is_archived INTEGER NOT NULL DEFAULT 0
- created_at TEXT NOT NULL
- updated_at TEXT NOT NULL

Foreign key:
- owner_person_id -> people.id

## 4. list_items
Items inside a list.

Suggested columns:
- id INTEGER PRIMARY KEY
- list_id INTEGER NOT NULL
- item_text TEXT NOT NULL
- quantity TEXT
- status TEXT NOT NULL DEFAULT 'open'
- added_by_person_id INTEGER
- source_interface TEXT
- notes TEXT
- created_at TEXT NOT NULL
- updated_at TEXT NOT NULL
- completed_at TEXT

Foreign keys:
- list_id -> lists.id
- added_by_person_id -> people.id

---

## 5. recipes
Recipe metadata and summary.

Suggested columns:
- id INTEGER PRIMARY KEY
- title TEXT NOT NULL
- source_type TEXT NOT NULL DEFAULT 'manual'
- source_name TEXT
- description TEXT
- instructions TEXT
- tags TEXT
- cuisine TEXT
- prep_minutes INTEGER
- cook_minutes INTEGER
- servings TEXT
- created_at TEXT NOT NULL
- updated_at TEXT NOT NULL

## 6. recipe_ingredients
Normalized ingredients per recipe.

Suggested columns:
- id INTEGER PRIMARY KEY
- recipe_id INTEGER NOT NULL
- ingredient_name TEXT NOT NULL
- quantity TEXT
- unit TEXT
- notes TEXT
- created_at TEXT NOT NULL

Foreign key:
- recipe_id -> recipes.id

This table enables ingredient search.

---

## 7. devices
Known controllable devices or targets.

Suggested columns:
- id INTEGER PRIMARY KEY
- name TEXT NOT NULL
- device_type TEXT NOT NULL
- room_name TEXT
- provider TEXT
- target_identifier TEXT
- is_active INTEGER NOT NULL DEFAULT 1
- metadata_json TEXT
- created_at TEXT NOT NULL
- updated_at TEXT NOT NULL

Examples:
- office_led_string
- kitchen_speaker
- theo_room_light_stub

## 8. device_actions_log
Records attempted device actions.

Suggested columns:
- id INTEGER PRIMARY KEY
- device_id INTEGER
- action_name TEXT NOT NULL
- action_payload_json TEXT
- requested_by_person_id INTEGER
- source_interface TEXT
- result_status TEXT NOT NULL
- result_message TEXT
- created_at TEXT NOT NULL

Foreign keys:
- device_id -> devices.id
- requested_by_person_id -> people.id

---

## 9. calendar_accounts
Stores calendar sources per person.

Suggested columns:
- id INTEGER PRIMARY KEY
- person_id INTEGER NOT NULL
- account_name TEXT NOT NULL
- provider TEXT NOT NULL
- external_identifier TEXT
- is_active INTEGER NOT NULL DEFAULT 1
- created_at TEXT NOT NULL
- updated_at TEXT NOT NULL

Foreign key:
- person_id -> people.id

## 10. calendar_events
Cached event data for summaries.

Suggested columns:
- id INTEGER PRIMARY KEY
- calendar_account_id INTEGER
- external_event_id TEXT
- person_id INTEGER
- title TEXT NOT NULL
- start_at TEXT NOT NULL
- end_at TEXT
- location TEXT
- description TEXT
- is_all_day INTEGER NOT NULL DEFAULT 0
- source_last_modified_at TEXT
- fetched_at TEXT NOT NULL
- created_at TEXT NOT NULL
- updated_at TEXT NOT NULL

Foreign keys:
- calendar_account_id -> calendar_accounts.id
- person_id -> people.id

---

## 11. provider_settings
Stores current AI routing configuration.

Suggested columns:
- id INTEGER PRIMARY KEY
- task_type TEXT NOT NULL
- provider_mode TEXT NOT NULL
- preferred_provider TEXT
- fallback_provider TEXT
- allow_cloud INTEGER NOT NULL DEFAULT 0
- local_model_name TEXT
- cloud_model_name TEXT
- created_at TEXT NOT NULL
- updated_at TEXT NOT NULL

Examples of task_type:
- home_control
- family_assistant
- calendar_summary
- recipe_helper
- coding

---

## 12. conversations
Stores interaction sessions.

Suggested columns:
- id INTEGER PRIMARY KEY
- source_interface TEXT NOT NULL
- person_id INTEGER
- session_key TEXT
- started_at TEXT NOT NULL
- ended_at TEXT
- metadata_json TEXT

Foreign key:
- person_id -> people.id

## 13. conversation_messages
Stores prompts, commands, responses, and tool traces.

Suggested columns:
- id INTEGER PRIMARY KEY
- conversation_id INTEGER NOT NULL
- role TEXT NOT NULL
- message_type TEXT NOT NULL
- content TEXT
- task_type TEXT
- provider_used TEXT
- tool_called TEXT
- latency_ms INTEGER
- created_at TEXT NOT NULL

Foreign key:
- conversation_id -> conversations.id

This is extremely useful for debugging and later learning.

---

## 14. permissions_rules
Stores policy rules for behavior.

Suggested columns:
- id INTEGER PRIMARY KEY
- subject_type TEXT NOT NULL
- subject_id INTEGER
- rule_name TEXT NOT NULL
- rule_value TEXT NOT NULL
- created_at TEXT NOT NULL
- updated_at TEXT NOT NULL

Examples:
- child homework direct answer policy
- lock control restrictions
- cloud disallowed for child profiles

---

## 15. reminders
Structured reminders and notification requests.

Suggested columns:
- id INTEGER PRIMARY KEY
- person_id INTEGER
- title TEXT NOT NULL
- reminder_text TEXT NOT NULL
- due_at TEXT
- status TEXT NOT NULL DEFAULT 'active'
- delivery_target TEXT
- created_by_person_id INTEGER
- created_at TEXT NOT NULL
- updated_at TEXT NOT NULL
- completed_at TEXT

Foreign keys:
- person_id -> people.id
- created_by_person_id -> people.id

---

## 16. system_events
Low-level system logging.

Suggested columns:
- id INTEGER PRIMARY KEY
- event_type TEXT NOT NULL
- severity TEXT NOT NULL
- message TEXT NOT NULL
- metadata_json TEXT
- created_at TEXT NOT NULL

Use this for:
- provider failures
- Discord errors
- STT errors
- startup events
- device call failures

---

# Suggested indexes

Create indexes on:
- list_items.list_id
- recipe_ingredients.ingredient_name
- devices.name
- calendar_events.person_id
- calendar_events.start_at
- conversation_messages.conversation_id
- provider_settings.task_type
- reminders.person_id
- reminders.due_at

---

# Suggested enums / controlled values

## `role`
- adult
- child
- guest
- system

## `profile_type`
- adult
- child
- guest

## `source_interface`
- dashboard
- discord
- voice
- api
- system

## `device_type`
- light
- speaker
- bluetooth_target
- test_stub
- switch
- sensor

## `provider_mode`
- local
- cloud
- hybrid
- direct_tool

## `message_type`
- command
- prompt
- response
- tool_result
- system

---

# Minimal phase 1 schema

If you want to start lighter, phase 1 can begin with just these tables:
- people
- profiles
- lists
- list_items
- recipes
- recipe_ingredients
- devices
- calendar_events
- provider_settings
- conversations
- conversation_messages
- system_events

Then add:
- permissions_rules
- reminders
- calendar_accounts
- device_actions_log

---

# Recommended database implementation path

## Start with
- raw SQLite file
- SQLAlchemy models or simple repository layer
- seed script for demo data

## Later
- migrations
- backup automation
- export/import scripts
- optional Postgres if concurrency becomes important

SQLite is fine until you actually hit a limit.

