from dotenv import load_dotenv
load_dotenv()
import os

def secret_configured(name:str)->bool:
    return bool(os.getenv(name,"").strip())

def safe_config_status()->dict[str,bool]:
    return {key:secret_configured(key) for key in ("OPENAI_API_KEY","GROQ_API_KEY","GEMINI_API_KEY","ANTHROPIC_API_KEY","AURA_DEVICE_TOKEN")}
