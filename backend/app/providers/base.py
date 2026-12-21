from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

@dataclass
class AIRequest:
    messages: list[dict[str, str]]
    model: str | None = None
    temperature: float = 0.7
    max_tokens: int | None = None

class AIProvider(ABC):
    name: str
    @abstractmethod
    async def is_available(self) -> bool: ...
    @abstractmethod
    async def generate(self, request: AIRequest) -> str: ...
    async def stream(self, request: AIRequest) -> AsyncIterator[str]:
        yield await self.generate(request)
    async def list_models(self) -> list[str]:
        return []
