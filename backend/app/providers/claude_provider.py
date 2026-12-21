import httpx
from backend.app.providers.base import AIProvider, AIRequest

class ClaudeProvider(AIProvider):
    """Native Anthropic Messages API adapter (not an OpenAI-compatible shim)."""
    name="claude"
    def __init__(self,api_key:str,base_url:str="https://api.anthropic.com"):
        self.api_key=api_key
        self.base_url=base_url.rstrip("/")
    async def is_available(self)->bool:
        return bool(self.api_key)
    async def generate(self,request:AIRequest)->str:
        if not request.model:
            raise ValueError("Select a Claude model explicitly.")
        system="\n\n".join(m["content"] for m in request.messages if m.get("role")=="system")
        messages=[{"role":m["role"],"content":m["content"]} for m in request.messages if m.get("role") in ("user","assistant")]
        payload={"model":request.model,"max_tokens":request.max_tokens or 1024,"messages":messages,"temperature":request.temperature}
        if system: payload["system"]=system
        async with httpx.AsyncClient(timeout=90) as client:
            response=await client.post(self.base_url+"/v1/messages",
                headers={"x-api-key":self.api_key,"anthropic-version":"2023-06-01","content-type":"application/json"},
                json=payload)
            response.raise_for_status()
            data=response.json()
        return "".join(part.get("text","") for part in data.get("content",[]) if part.get("type")=="text")
