"""Token-aware conversation context budgeting for the local-first chat pipeline."""
from __future__ import annotations

import math
from collections.abc import Mapping


def estimate_tokens(text: str, chars_per_token: int = 3) -> int:
    if not isinstance(text, str) or not text:
        return 0
    return math.ceil(len(text) / max(1, chars_per_token))


def _message_cost(message: Mapping[str, object]) -> int:
    return estimate_tokens(str(message.get("content", ""))) + 4


def _truncate(text: str, token_budget: int) -> str:
    char_budget = max(0, token_budget - 4) * 3
    if len(text) <= char_budget:
        return text
    marker = "\n[Earlier content truncated to fit AURA context budget]"
    if char_budget <= len(marker):
        return text[:char_budget]
    return text[:char_budget - len(marker)] + marker


def fit_context(messages: list[dict], max_tokens: int = 6000, memory_tokens: int = 1000) -> list[dict]:
    """Keep system identity, bound memory context, and prioritize newest turns."""
    if not isinstance(messages, list) or max_tokens < 1:
        return []
    valid = [
        {"role": item.get("role"), "content": item.get("content")}
        for item in messages
        if isinstance(item, dict)
        and item.get("role") in {"system", "user", "assistant"}
        and isinstance(item.get("content"), str)
        and item["content"].strip()
    ]
    systems = [item for item in valid if item["role"] == "system"]
    conversation = [item for item in valid if item["role"] != "system"]
    if not systems:
        systems = [{"role": "system", "content": "You are AURA, a helpful and accurate AI assistant."}]

    result_system = []
    used = 0
    identity = systems[0]
    identity_cost = _message_cost(identity)
    if identity_cost > max_tokens:
        identity = {"role": "system", "content": _truncate(identity["content"], max_tokens)}
        identity_cost = _message_cost(identity)
    result_system.append(identity)
    used += identity_cost

    remaining_systems = systems[1:]
    for item in remaining_systems:
        remaining = max_tokens - used
        if remaining <= 4:
            break
        budget = min(memory_tokens, remaining)
        content = _truncate(item["content"], budget)
        candidate = {"role": "system", "content": content}
        cost = _message_cost(candidate)
        if content.strip() and cost <= remaining:
            result_system.append(candidate)
            used += cost

    selected = []
    for item in reversed(conversation):
        remaining = max_tokens - used
        if remaining <= 4:
            break
        candidate = item
        cost = _message_cost(candidate)
        if cost > remaining and not selected:
            candidate = {"role": item["role"], "content": _truncate(item["content"], remaining)}
            cost = _message_cost(candidate)
        if cost > remaining:
            break
        selected.append(candidate)
        used += cost

    selected.reverse()
    return result_system + selected


def context_stats(messages: list[dict], max_tokens: int = 6000) -> dict:
    total = sum(_message_cost(item) for item in messages if isinstance(item, dict))
    return {"message_count": len(messages), "estimated_tokens": total,
            "max_tokens": max_tokens, "within_budget": total <= max_tokens}
