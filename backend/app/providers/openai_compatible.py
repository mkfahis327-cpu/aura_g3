import httpx
from backend.app.providers.base import AIProvider, AIRequest

class OpenAICompatibleProvider(AIProvider):
    def __init__(self, name: str, base_url: str, api_key: str):
        self.name, self.base_url, self.api_key = name, base_url.rstrip("/"), api_key
    async def is_available(self) -> bool:
        return bool(self.api_key and self.base_url)
    async def generate(self, request: AIRequest) -> str:
        if not request.model:
            raise ValueError(f"Select a model for provider '{self.name}'.")
        payload = {"model": request.model, "messages": request.messages, "temperature": request.temperature}
        if request.max_tokens: payload["max_tokens"] = request.max_tokens
        async with httpx.AsyncClient(timeout=90) as client:
            response = await client.post(self.base_url + "/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"}, json=payload)
            response.raise_for_status()
            data = response.json()
        return data["choices"][0]["message"]["content"]
