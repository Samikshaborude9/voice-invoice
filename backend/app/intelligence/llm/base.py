from abc import ABC, abstractmethod


class LLMProvider(ABC):
    @property
    @abstractmethod
    def provider_name(self) -> str:
        pass

    @property
    @abstractmethod
    def model_name(self) -> str:
        pass

    @abstractmethod
    async def complete_json(self, system_prompt: str, user_prompt: str) -> str:
        """Return raw JSON string from the model."""
        pass
