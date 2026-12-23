import json

import httpx

from backend.app.providers.base import AIProvider, AIRequest


class OpenAICompatibleProvider(AIProvider):
    """Adapter for providers exposing the OpenAI Chat Completions API."""

    def __init__(self, name: str, base_url: str, api_key: str):
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key

    async def is_available(self) -> bool:
        # This checks local configuration only, not remote API health or billing.
        return bool(self.api_key and self.base_url)

    def _payload(self, request: AIRequest, *, stream: bool = False) -> dict:
        if not request.model:
            raise ValueError(f"Select a model for provider '{self.name}'.")
        payload = {
            "model": request.model,
            "messages": request.messages,
            "temperature": request.temperature,
        }
        if request.max_tokens:
            payload["max_tokens"] = request.max_tokens
        if stream:
            payload["stream"] = True
        return payload

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "text/event-stream",
        }

    async def generate(self, request: AIRequest) -> str:
        payload = self._payload(request)
        async with httpx.AsyncClient(timeout=90) as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=payload,
            )
            response.raise_for_status()
            data = response.json()
        try:
            return data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError(
                f"{self.name} returned an unexpected Chat Completions response."
            ) from exc

    async def stream(self, request: AIRequest):
        """Yield text deltas from an OpenAI-compatible SSE response."""
        payload = self._payload(request, stream=True)
        async with httpx.AsyncClient(timeout=httpx.Timeout(90, read=180)) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=payload,
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        return
                    try:
                        event = json.loads(data)
                    except json.JSONDecodeError as exc:
                        raise RuntimeError(
                            f"{self.name} returned malformed streaming data."
                        ) from exc

                    if "error" in event:
                        error = event["error"]
                        message = error.get("message", str(error)) if isinstance(error, dict) else str(error)
                        raise RuntimeError(f"{self.name} streaming error: {message}")

                    choices = event.get("choices") or []
                    if not choices:
                        continue
                    delta = choices[0].get("delta") or {}
                    content = delta.get("content")
                    if isinstance(content, str) and content:
                        yield content
