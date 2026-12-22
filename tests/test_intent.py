from backend.app.services.intent import classify_intent


def test_classifies_greeting():
    result = classify_intent("Hey AURA!")
    assert result["intent"] == "greeting"
    assert result["type"] == "conversation"


def test_classifies_planning_request_without_executing_actions():
    result = classify_intent("Create a roadmap for my AURA project")
    assert result["intent"] == "planning"
    assert result["specialist"] == "planner"
    assert result["needs_clarification"] is False


def test_ambiguous_device_command_requires_clarification():
    result = classify_intent("turn it off")
    assert result["needs_clarification"] is True
    assert result["intent"] == "unknown"


def test_blank_message_is_ambiguous():
    assert classify_intent("   ")["needs_clarification"] is True
