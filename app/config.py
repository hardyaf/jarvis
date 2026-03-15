from pathlib import Path
from pydantic import BaseModel
from dotenv import load_dotenv
import os

load_dotenv()

class Settings(BaseModel):
    app_env: str = os.getenv("APP_ENV", "development")
    model_provider: str = os.getenv("MODEL_PROVIDER", "cloud")
    coding_provider: str = os.getenv("CODING_PROVIDER", "cloud")
    database_path: str = os.getenv("DATABASE_PATH", "./data/app.db")
    discord_enabled: bool = os.getenv("DISCORD_ENABLED", "false").lower() == "true"
    voice_enabled: bool = os.getenv("VOICE_ENABLED", "false").lower() == "true"
    allow_cloud_for_coding: bool = os.getenv("ALLOW_CLOUD_FOR_CODING", "true").lower() == "true"
    allow_cloud_for_family: bool = os.getenv("ALLOW_CLOUD_FOR_FAMILY", "false").lower() == "true"
    log_level: str = os.getenv("LOG_LEVEL", "DEBUG")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    discord_bot_token: str = os.getenv("DISCORD_BOT_TOKEN", "")
    local_model_url: str = os.getenv("LOCAL_MODEL_URL", "http://127.0.0.1:11434")

settings = Settings()

# Ensure local data directories exist
Path("data").mkdir(exist_ok=True)
Path("data/logs").mkdir(parents=True, exist_ok=True)
Path("data/backups").mkdir(parents=True, exist_ok=True)
