from unittest.mock import AsyncMock, patch
import pytest
from backend.app.services.titles import fallback_title, generate_conversation_title

def test_fallback_title_is_short_and_nonempty():
    title = fallback_title("Build a complete AURA local AI assistant with memory and tools")
    assert title == "Build a complete AURA local"

@pytest.mark.asyncio
async def test_model_title_uses_reference_three_to_six_word_format():
    with patch("backend.app.services.titles.provider_manager.generate", new=AsyncMock(return_value="AURA Memory Architecture")):
        title = await generate_conversation_title("Help me design memory for AURA")
    assert title == "AURA Memory Architecture"

@pytest.mark.asyncio
async def test_invalid_model_title_uses_fallback():
    with patch("backend.app.services.titles.provider_manager.generate", new=AsyncMock(return_value="AURA")):
        title = await generate_conversation_title("Build a useful AURA project workspace")
    assert title == "Build a useful AURA project"
