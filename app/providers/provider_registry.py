from app.providers.cloud_provider import CloudProvider
from app.providers.local_provider import LocalProvider
from app.providers.hybrid_provider import HybridProvider

def get_provider(name: str):
    lookup = {
        "cloud": CloudProvider,
        "local": LocalProvider,
        "hybrid": HybridProvider,
    }
    provider_cls = lookup.get(name.lower(), CloudProvider)
    return provider_cls()
