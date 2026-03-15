from app.providers.base import ModelProvider

class LocalProvider(ModelProvider):
    name = "local"

    def ask(self, task_type: str, prompt: str, context: dict | None = None) -> str:
        # Stub for initial setup. Replace with actual local model integration.
        return f"[local stub] task_type={task_type} prompt={prompt}"
