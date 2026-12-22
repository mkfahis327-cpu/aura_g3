from backend.app.core.identity import AURA_SYSTEM_PROMPT, with_aura_identity


def test_aura_identity_prompt_contains_project_definition():
    assert "Autonomous Understanding, Reasoning and Action" in AURA_SYSTEM_PROMPT
    assert "digital twin" in AURA_SYSTEM_PROMPT.lower()
    assert "Planning is not execution" in AURA_SYSTEM_PROMPT


def test_aura_identity_is_prepended_without_losing_messages():
    original = [{"role": "user", "content": "What is AURA?"}]
    result = with_aura_identity(original)

    assert result[0]["role"] == "system"
    assert "You are AURA" in result[0]["content"]
    assert result[1] == original[0]
    assert len(result) == 2

def test_identity_allows_benign_device_status_questions_without_claiming_access():
    assert "Do not refuse a benign question" in AURA_SYSTEM_PROMPT
    assert "connection cannot be confirmed" in AURA_SYSTEM_PROMPT
    assert "Do not claim to have accessed a camera" in AURA_SYSTEM_PROMPT

