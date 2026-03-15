from app.providers.base import ModelProvider
from app.providers.cloud_provider import CloudProvider
from app.providers.local_provider import LocalProvider

class HybridProvider(ModelProvider):
    name = "hybrid"

    def __init__(self):
        self.cloud = CloudProvider()
        self.local = LocalProvider()

    def ask(self, task_type: str, prompt: str, context: dict | None = None) -> str:
        if task_type == "coding":
            return self.cloud.ask(task_type, prompt, context)
        return self.local.ask(task_type, prompt, context)
