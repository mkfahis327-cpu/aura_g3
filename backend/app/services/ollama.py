import httpx
from backend.app.core.config import get_settings

class OllamaError(RuntimeError):
    pass

class OllamaService:
    def __init__(self) -> None:
        self.settings = get_settings()

    async def list_models(self) -> list[dict]:
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                response = await client.get(f"{self.settings.ollama_url}/api/tags")
                response.raise_for_status()
                return response.json().get("models", [])
        except (httpx.HTTPError, ValueError) as exc:
            raise OllamaError(f"Cannot reach Ollama at {self.settings.ollama_url}: {exc}") from exc

    async def is_available(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=3) as client:
                response = await client.get(f"{self.settings.ollama_url}/api/tags")
                return response.is_success
        except httpx.HTTPError:
            return False

    async def generate(self, messages: list[dict], model: str | None = None) -> str:
        payload = {
            "model": model or self.settings.default_model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": 0.7},
        }
        try:
            async with httpx.AsyncClient(timeout=self.settings.request_timeout) as client:
                response = await client.post(f"{self.settings.ollama_url}/api/chat", json=payload)
                response.raise_for_status()
                return response.json()["message"]["content"]
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            raise OllamaError(str(exc)) from exc

    async def stream(self, messages: list[dict], model: str | None = None):
        payload = {
            "model": model or self.settings.default_model,
            "messages": messages,
            "stream": True,
            "options": {"temperature": 0.7},
        }
        try:
            async with httpx.AsyncClient(timeout=None) as client:
                async with client.stream("POST", f"{self.settings.ollama_url}/api/chat", json=payload) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if not line:
                            continue
                        import json
                        data = json.loads(line)
                        token = data.get("message", {}).get("content", "")
                        if token:
                            yield token
                        if data.get("done"):
                            break
        except (httpx.HTTPError, ValueError) as exc:
            raise OllamaError(str(exc)) from exc
