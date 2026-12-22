import os
from dotenv import load_dotenv
load_dotenv()
from backend.app.providers.base import AIProvider, AIRequest
from backend.app.providers.ollama_provider import OllamaProvider
from backend.app.providers.openai_compatible import OpenAICompatibleProvider
from backend.app.providers.claude_provider import ClaudeProvider

class ProviderManager:
    """Providers are explicitly selected; cloud calls never happen as an implicit fallback."""
    def __init__(self):
        self.providers:dict[str,AIProvider]={"ollama":OllamaProvider()}
        self._register_cloud("openai","https://api.openai.com/v1","OPENAI_API_KEY")
        self._register_cloud("groq","https://api.groq.com/openai/v1","GROQ_API_KEY")
        self._register_cloud("gemini",os.getenv("GEMINI_OPENAI_BASE_URL","https://generativelanguage.googleapis.com/v1beta/openai"),"GEMINI_API_KEY")
        claude_key=os.getenv("ANTHROPIC_API_KEY")
        if claude_key:
            self.providers["claude"]=ClaudeProvider(claude_key,os.getenv("CLAUDE_API_BASE_URL","https://api.anthropic.com"))
    def _register_cloud(self,name:str,base_url:str,key_name:str):
        key=os.getenv(key_name)
        if key: self.providers[name]=OpenAICompatibleProvider(name,base_url,key)
    def available_names(self)->list[str]: return list(self.providers)
    async def availability(self)->dict[str,bool]:
        result={}
        for name,provider in self.providers.items():
            try: result[name]=await provider.is_available()
            except Exception: result[name]=False
        return result
    def get(self,name:str|None=None)->AIProvider:
        selected=name or os.getenv("AURA_DEFAULT_PROVIDER","ollama")
        if selected not in self.providers:
            raise ValueError(f"Provider '{selected}' is not configured. Configure its key or select another provider.")
        return self.providers[selected]
    async def generate(self,request:AIRequest,provider:str|None=None)->str:
        return await self.get(provider).generate(request)
    async def stream(self,request:AIRequest,provider:str|None=None):
        async for token in self.get(provider).stream(request):
            yield token

provider_manager=ProviderManager()
