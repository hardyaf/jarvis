from abc import ABC, abstractmethod

class ModelProvider(ABC):
    name: str = "base"

    @abstractmethod
    def ask(self, task_type: str, prompt: str, context: dict | None = None) -> str:
        raise NotImplementedError
