from collections.abc import AsyncIterator
from backend.app.providers.base import AIProvider, AIRequest
from backend.app.services.ollama import OllamaService

class OllamaProvider(AIProvider):
    name = "ollama"
    def __init__(self): self.client = OllamaService()
    async def is_available(self) -> bool: return await self.client.is_available()
    async def generate(self, request: AIRequest) -> str:
        return await self.client.generate(request.messages, request.model)
    async def stream(self, request: AIRequest) -> AsyncIterator[str]:
        async for token in self.client.stream(request.messages, request.model):
            yield token
    async def list_models(self) -> list[str]:
        return [str(x.get("name")) for x in await self.client.list_models() if x.get("name")]
