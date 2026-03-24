from pathlib import Path
from pydantic import BaseModel
from dotenv import load_dotenv
import os

load_dotenv()


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str) -> int | None:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return None
    return int(raw)


class Settings(BaseModel):
    app_env: str = os.getenv("APP_ENV", "development")
    model_provider: str = os.getenv("MODEL_PROVIDER", "cloud")
    coding_provider: str = os.getenv("CODING_PROVIDER", "cloud")
    database_path: str = os.getenv("DATABASE_PATH", "./data/app.db")
    discord_enabled: bool = _env_bool("DISCORD_ENABLED", False)
    voice_enabled: bool = _env_bool("VOICE_ENABLED", False)
    allow_cloud_for_coding: bool = _env_bool("ALLOW_CLOUD_FOR_CODING", True)
    allow_cloud_for_family: bool = _env_bool("ALLOW_CLOUD_FOR_FAMILY", False)
    log_level: str = os.getenv("LOG_LEVEL", "DEBUG")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    discord_bot_token: str = os.getenv("DISCORD_BOT_TOKEN", "")
    discord_command_prefix: str = os.getenv("DISCORD_COMMAND_PREFIX", "!")
    discord_command_channel_id: int | None = _env_int("DISCORD_COMMAND_CHANNEL_ID")
    discord_permissions_path: str = os.getenv(
        "DISCORD_PERMISSIONS_PATH",
        "permissions/discord_permissions.yaml",
    )
    google_permissions_path: str = os.getenv(
        "GOOGLE_PERMISSIONS_PATH",
        "permissions/google_permissions.yaml",
    )
    intent_classifier_path: str = os.getenv(
        "INTENT_CLASSIFIER_PATH",
        "permissions/task_intents.yaml",
    )
    function_intents_path: str = os.getenv(
        "FUNCTION_INTENTS_PATH",
        "calandar_list_functions.json",
    )
    local_model_url: str = os.getenv("LOCAL_MODEL_URL", "http://127.0.0.1:11434")
    local_nlu_enabled: bool = _env_bool("LOCAL_NLU_ENABLED", True)
    local_nlu_model: str = os.getenv("LOCAL_NLU_MODEL", "qwen2.5:3b")
    local_nlu_timeout_seconds: int = int(os.getenv("LOCAL_NLU_TIMEOUT_SECONDS", "20"))
    lists_backend: str = os.getenv("LISTS_BACKEND", "jarvis")
    calendar_backend: str = os.getenv("CALENDAR_BACKEND", "jarvis")
    moltbot_bridge_url: str = os.getenv("MOLTBOT_BRIDGE_URL", "")
    moltbot_bridge_token: str = os.getenv("MOLTBOT_BRIDGE_TOKEN", "")
    moltbot_bridge_timeout_seconds: int = int(os.getenv("MOLTBOT_BRIDGE_TIMEOUT_SECONDS", "20"))

settings = Settings()

# Ensure local data directories exist
Path("data").mkdir(exist_ok=True)
Path("data/logs").mkdir(parents=True, exist_ok=True)
Path("data/backups").mkdir(parents=True, exist_ok=True)
