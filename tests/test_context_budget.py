from backend.app.services.context_budget import context_stats, fit_context


def test_context_budget_preserves_newest_message_and_system_identity():
    messages = [
        {"role": "system", "content": "AURA system identity"},
        {"role": "user", "content": "old " * 1000},
        {"role": "assistant", "content": "old response " * 1000},
        {"role": "user", "content": "Newest request must remain"},
    ]
    result = fit_context(messages, max_tokens=120, memory_tokens=20)
    assert result[0]["content"] == "AURA system identity"
    assert result[-1]["content"] == "Newest request must remain"
    assert context_stats(result, 120)["within_budget"]


def test_context_budget_keeps_recent_messages_in_chronological_order():
    messages = [
        {"role": "system", "content": "identity"},
        {"role": "user", "content": "first"},
        {"role": "assistant", "content": "second"},
        {"role": "user", "content": "third"},
    ]
    result = fit_context(messages, max_tokens=200)
    assert [item["content"] for item in result[1:]] == ["first", "second", "third"]


def test_context_budget_drops_invalid_messages():
    result = fit_context([{"role": "tool", "content": "bad"}, None], max_tokens=100)
    assert result[0]["role"] == "system"
    assert len(result) == 1
