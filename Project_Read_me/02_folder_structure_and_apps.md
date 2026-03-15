# Moltbot Folder Structure and Required Applications

## Goal

Keep the codebase modular enough that:
- phase 1 runs from the desktop in VS Code
- phase 2 can be moved to an always-on server
- local/cloud AI can be switched without rewriting tools
- interfaces like Discord, voice, and browser UI all hit the same core services

---

# Recommended top-level repo structure

```text
moltbot/
  README.md
  .gitignore
  .env.example
  requirements.txt
  pyproject.toml
  run.py

  docs/
    phase_plan.md
    architecture_notes.md
    api_contracts.md

  config/
    settings.yaml
    prompts/
      system/
      routing/
      personas/
    profiles/
      adults.yaml
      kids.yaml

  data/
    app.db
    backups/
    imports/
    exports/
    recipes/
    logs/
    fixtures/

  app/
    main.py
    config.py
    dependencies.py
    constants.py

    api/
      routes/
        health.py
        ask.py
        lists.py
        calendar.py
        recipes.py
        devices.py
        providers.py
        voice.py
        discord_webhooks.py

    core/
      router.py
      intent_parser.py
      task_classifier.py
      response_formatter.py
      exceptions.py

    providers/
      base.py
      cloud_provider.py
      local_provider.py
      hybrid_provider.py
      provider_registry.py

    tools/
      lists/
        service.py
        repository.py
        schemas.py
      calendar/
        service.py
        repository.py
        schemas.py
      recipes/
        service.py
        repository.py
        schemas.py
      devices/
        service.py
        repository.py
        schemas.py
      solar/
        service.py
        repository.py
        schemas.py
      music/
        service.py
        repository.py
        schemas.py

    services/
      stt/
        service.py
      tts/
        service.py
      discord/
        bot.py
      memory/
        service.py
      permissions/
        service.py
      notifications/
        service.py
      logging/
        service.py

    db/
      connection.py
      migrations.py
      seed.py
      models.py

    schemas/
      common.py
      api.py
      provider.py
      domain.py

    ui/
      dashboard_templates/
      static/

  scripts/
    dev_start.ps1
    dev_start.bat
    seed_data.py
    backup_db.py
    export_recipes.py
    import_recipes.py
    smoke_test.py

  tests/
    unit/
    integration/
    fixtures/
```

---

# Minimal version for phase 1

If the full structure feels too big initially, start with this trimmed version:

```text
moltbot/
  README.md
  .env
  requirements.txt
  run.py

  app/
    main.py
    router.py
    config.py

    providers/
      base.py
      cloud.py
      local.py

    tools/
      lists.py
      calendar.py
      recipes.py
      devices.py

    interfaces/
      discord_bot.py
      voice_loop.py
      dashboard_api.py

    services/
      memory.py
      permissions.py

    db.py

  data/
    app.db
    recipes/
    logs/

  tests/
```

You can grow into the larger structure later.

---

# What each area is responsible for

## `app/core`
Central orchestration logic:
- classify task
- choose direct tool vs provider
- enforce permissions
- standardize responses

## `app/providers`
Every AI backend should implement the same interface:
- cloud
- local
- hybrid

This is the main anti-lock-in layer.

## `app/tools`
Household functions that should work independently of AI:
- lists
- recipes
- calendar
- devices
- solar
- music

## `app/services`
Cross-cutting concerns:
- speech-to-text
- text-to-speech
- Discord
- memory
- permissions
- notifications

## `app/api`
FastAPI or equivalent endpoints for:
- local dashboard
- test harnesses
- command submission
- debugging

## `data`
Everything local and durable:
- SQLite DB
- imports
- logs
- recipe files
- backups

## `scripts`
Developer convenience:
- start dev server
- seed DB
- run smoke tests
- backup DB

---

# Applications and tools to install

## Required for phase 1

### 1. Python
Use:
- Python 3.11 or 3.12

### 2. VS Code
Primary dev environment.

Recommended extensions:
- Python
- Pylance
- Ruff or Flake8
- SQLite viewer
- Markdown All in One
- GitLens

### 3. Git
For version control.

### 4. SQLite tools
You can use either:
- VS Code SQLite extension
- DB Browser for SQLite

### 5. Discord account + bot application
Needed for remote interface testing.

---

# Python packages likely needed

## Core app
- fastapi
- uvicorn
- pydantic
- python-dotenv

## DB
- sqlalchemy
- aiosqlite or sqlite3
- alembic later if needed

## Discord
- discord.py

## Voice
- faster-whisper or equivalent later
- sounddevice / pyaudio depending device choice
- pyttsx3 or local TTS option for early testing

## Utility
- requests
- httpx
- rich
- loguru or standard logging
- tenacity

## Testing
- pytest
- pytest-asyncio

---

# Optional but useful later

## Containerization
- Docker
- Docker Compose

Do not start here unless you want deployment parity early.

## Reverse proxy / service management later
- Nginx / Caddy
- systemd / NSSM / Windows Task Scheduler

## Local model serving later
- Ollama
- llama.cpp based runner
- LM Studio
- vLLM if hardware later supports it

---

# Expected runtime processes in phase 1

You will probably run these manually from VS Code or terminal:

1. **Main API / app server**
   - FastAPI app
2. **Discord bot**
   - same process or separate process
3. **Voice loop**
   - initially separate process is fine
4. **Optional local UI**
   - served by FastAPI or lightweight frontend

For the proof of concept, it is acceptable to keep them in one process if that is simpler.

---

# Recommended dev workflow

## Early workflow
- run app in VS Code
- edit Python files
- test through browser and Discord
- use SQLite locally
- keep `.env` for secrets

## Later workflow
- split app into services
- add startup scripts
- move to dedicated always-on machine
- optionally containerize

---

# Suggested environment variables

```env
APP_ENV=development
MODEL_PROVIDER=cloud
CODING_PROVIDER=cloud
DATABASE_PATH=./data/app.db
DISCORD_ENABLED=true
VOICE_ENABLED=false
ALLOW_CLOUD_FOR_CODING=true
ALLOW_CLOUD_FOR_FAMILY=false
LOG_LEVEL=DEBUG
```

Add more later for:
- Discord token
- OpenAI key
- local model URL
- calendar credentials
- Enphase credentials
