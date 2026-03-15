from app.providers.base import ModelProvider

class CloudProvider(ModelProvider):
    name = "cloud"

    def ask(self, task_type: str, prompt: str, context: dict | None = None) -> str:
        # Stub for initial setup. Replace with actual OpenAI/cloud integration.
        return f"[cloud stub] task_type={task_type} prompt={prompt}"
