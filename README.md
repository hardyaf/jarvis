# Moltbot

Moltbot is a modular home-assistant project designed to start as a desktop proof of concept and grow into an always-on home system with local/cloud AI switching.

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
python run.py
```

Open:
- API docs: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/health`

## Project structure
See the `/docs` folder for architecture, phases, and DB notes.
