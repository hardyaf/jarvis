# Jarvis

Jarvis is a modular home-assistant project designed to start as a desktop proof of concept and grow into an always-on home system with local/cloud AI switching.

## Phase 1 goals
- Calendar summary generation
- List creation and retrieval
- Discord interface
- Voice interface
- Recipe retrieval
- Device stubs for lights/music targets

## Quick start

```bash
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1

pip install -r requirements.txt
copy .env.example .env
python scripts/run_jarvis_stack.py
```

Open:
- API docs: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/health`
- Voice test page: `http://127.0.0.1:8000/voice`

## Discord milestone 1
1. Set these values in `.env`:
   - `DISCORD_ENABLED=true`
   - `DISCORD_BOT_TOKEN=<your bot token>`
   - Optional: `DISCORD_PERMISSIONS_PATH=permissions/discord_permissions.yaml`
2. Enable `Message Content Intent` for your bot in the Discord Developer Portal.
3. Put guild/channel/user/role policy in [permissions/discord_permissions.yaml](permissions/discord_permissions.yaml).
   - Use `defaults.allowed_guild_ids` for strict server allowlist.
4. Keep `.env` for secrets and runtime toggles only.
5. Start the bot:

```bash
python scripts/run_discord_bot.py
```

Supported commands:
- `!add milk to groceries`
- `!show groceries`
- `!get list groceries`

## Permissions config model
Use YAML for readable integration policy and .env for secrets.

Files:
- [permissions/discord_permissions.yaml](permissions/discord_permissions.yaml)
- [permissions/google_permissions.yaml](permissions/google_permissions.yaml)
- [permissions/task_intents.yaml](permissions/task_intents.yaml)

Google notes:
- Gmail and Calendar support multi-account entries via `accounts`.
- Person routing for calendar uses `calendar.people[]` with `account_key`.
- Keep OAuth secrets in `.env` and reference them in YAML with `${VAR_NAME}`.
- Lists persist in local SQLite.
- Calendar and Gmail data are live-read from Google APIs (not persisted locally by default).
- Optional local NLU fallback can parse fuzzy calendar command text via Ollama.
- Lightweight intent classification rules live in `permissions/task_intents.yaml` and are loaded at startup.

Validate config:
- `python scripts/validate_permissions.py`
- Regex command references:
  - `docs/regex commands/tasks_lists.md`
  - `docs/regex commands/calandars.md`

Google Calendar live read:
1. Fill `.env` Google OAuth values:
   - `GOOGLE_OAUTH_CLIENT_ID`
   - `GOOGLE_OAUTH_CLIENT_SECRET`
   - optional `GOOGLE_OAUTH_PROJECT_ID`
   - Or set `oauth.client_credentials_file` in `permissions/google_permissions.yaml`
2. In `permissions/google_permissions.yaml`, set:
   - `calendar.enabled: true`
   - at least one calendar account under `calendar.accounts`
   - `calendar.people` bindings (`person_name` -> `calendar_id` + `account_key`)
3. Start Discord bot and use calendar commands directly (live Google reads).
4. Optional connectivity check:
   - `python scripts/run_google_calendar_sync.py --dry-run`

Local NLU fallback (optional, recommended):
1. Install Ollama: https://ollama.com/download
2. Pull a small local model (example):
   - `ollama pull qwen2.5:3b`
3. Keep these in `.env` (defaults already set in `.env.example`):
   - `LOCAL_NLU_ENABLED=true`
   - `LOCAL_NLU_MODEL=qwen2.5:3b`
   - `LOCAL_MODEL_URL=http://127.0.0.1:11434`
4. Start Ollama before running Jarvis.

Always-on stack launcher:
1. Configure `.env` (optional defaults already set):
   - `OLLAMA_AUTO_START=true`
   - `OLLAMA_START_COMMAND=ollama serve`
2. Run:
   - `python scripts/run_jarvis_stack.py` (always starts API; starts Discord when `DISCORD_ENABLED=true`)
3. Optional modes:
   - `python scripts/run_jarvis_stack.py --api`
   - `python scripts/run_jarvis_stack.py --discord`
   - `python scripts/run_jarvis_stack.py --no-ollama-autostart`

## Moltbot Merge Adapter Mode
List and calendar calls now route through an adapter layer so we can switch implementations per subsystem.

Default (no change from current behavior):
- `LISTS_BACKEND=jarvis`
- `CALENDAR_BACKEND=jarvis`

When you are ready to test Moltbot-backed tools:
1. Set in `.env`:
   - `LISTS_BACKEND=moltbot`
   - `CALENDAR_BACKEND=moltbot`
   - `MOLTBOT_BRIDGE_URL=<your bridge base url>`
   - Optional: `MOLTBOT_BRIDGE_TOKEN=<token>`
2. Keep existing `.env` + permissions YAML files for Discord/Google as-is.
3. Run parity tests before and after switching backend.

## Project structure
See the `/docs` folder for architecture, phases, and DB notes.

