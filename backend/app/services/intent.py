"""Lightweight, deterministic intent classification. Classification never executes tools."""
import re


_PATTERNS = (
    ("memory_storage", r"\b(remember that|save this|store this|don't forget)\b", 0.98, "memory"),
    ("memory_retrieval", r"\b(do you remember|what do you remember|what did i tell you|recall our)\b", 0.96, "memory"),
    ("planning", r"\b(plan|roadmap|milestones|timeline|organize my tasks)\b", 0.94, "planner"),
    ("coding", r"\b(write code|debug|implement|fix this code|python function|javascript function)\b", 0.93, "coding"),
    ("research", r"\b(search online|search the web|look up online|latest news|research online)\b", 0.96, "research"),
    ("file_operation", r"\b(open file|read file|edit file|delete file|list files)\b", 0.92, "file"),
    ("device_control", r"\b(turn on|turn off|unlock|lock the door|move the robot|control the motor)\b", 0.95, "device"),
)


def classify_intent(message: str) -> dict:
    text = " ".join(message.split()).strip()
    normalized = text.casefold().rstrip(" .!?")
    if not normalized:
        return {"type": "ambiguous", "intent": "unknown", "confidence": 1.0,
                "needs_clarification": True, "clarification": "What would you like AURA to do?"}
    if normalized in {"hello", "hi", "hey", "hello aura", "hi aura", "hey aura",
                      "good morning", "good afternoon", "good evening"}:
        return {"type": "conversation", "intent": "greeting", "confidence": 0.99,
                "needs_clarification": False, "specialist": None}
    if normalized in {"delete that", "delete it", "remove that", "remove it",
                      "change that", "do it", "turn it on", "turn it off"}:
        return {"type": "ambiguous", "intent": "unknown", "confidence": 0.95,
                "needs_clarification": True,
                "clarification": "What exactly would you like me to change or control?"}
    for category, pattern, confidence, specialist in _PATTERNS:
        if re.search(pattern, normalized):
            return {"type": "command", "intent": category, "confidence": confidence,
                    "needs_clarification": False, "specialist": specialist}
    if normalized.endswith("?") or normalized.split()[0] in {
        "what", "why", "when", "where", "who", "which", "how", "can", "could", "is", "are"
    }:
        return {"type": "question", "intent": "general_knowledge", "confidence": 0.9,
                "needs_clarification": False, "specialist": None}
    return {"type": "conversation", "intent": "general", "confidence": 0.65,
            "needs_clarification": False, "specialist": None}
