from app.config import settings
from app.providers.provider_registry import get_provider
from app.db.connection import get_session_factory

def get_settings():
    return settings

def get_model_provider():
    return get_provider(settings.model_provider)

def get_session_maker():
    return get_session_factory()
