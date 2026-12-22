"""Model-generated conversation titles matching the reference AURA title style."""
import re

from backend.app.providers.base import AIRequest
from backend.app.providers.manager import provider_manager


def fallback_title(message: str) -> str:
    words = " ".join(message.split()).split()
    return " ".join(words[:6]).strip(" .,:;!?-")[:50] or "New conversation"


async def generate_conversation_title(
    message: str, provider: str = "ollama", model: str | None = None
) -> str:
    """Ask the selected provider for a 3–6 word title; degrade gracefully."""
    fallback = fallback_title(message)
    prompt = (
        "Create a concise title for this conversation. Use 3 to 6 words, maximum 50 characters. "
        "Return only the title, without quotation marks, markdown, numbering, or explanation. "
        "Preserve the user's language when practical.\n\n"
        f"First user message: {message[:1800]}"
    )
    try:
        result = await provider_manager.generate(
            AIRequest(
                messages=[
                    {"role": "system", "content": "You generate short, accurate conversation titles."},
                    {"role": "user", "content": prompt},
                ],
                model=model,
                temperature=0.2,
                max_tokens=40,
            ),
            provider=provider,
        )
        title = " ".join(str(result).strip().strip('"\'\u0060').split())
        title = re.sub(r"^(title|conversation title)\s*:\s*", "", title, flags=re.IGNORECASE)
        title = title.strip(" .,:;!?-")
        if 3 <= len(title.split()) <= 6 and len(title) <= 50:
            return title
    except Exception:
        # A title must never prevent a chat request from completing.
        pass
    return fallback
