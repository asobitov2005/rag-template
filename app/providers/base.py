from abc import ABC, abstractmethod


class LLMProvider(ABC):
    name: str

    @abstractmethod
    async def complete(self, prompt: str, context: list[str]) -> str:
        raise NotImplementedError
