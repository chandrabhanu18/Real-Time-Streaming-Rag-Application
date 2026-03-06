import pytest

from core.config import Settings
from core.llm import LLMClient


@pytest.fixture
def settings_no_key():
    return Settings(openai_api_key=None)


@pytest.mark.asyncio
async def test_llm_fallback_stream(settings_no_key):
    llm = LLMClient(settings_no_key)
    tokens = []
    async for token in llm.stream_answer("test query", "some context"):
        tokens.append(token)
    assert len(tokens) > 0
    response = "".join(tokens)
    assert len(response) > 0


@pytest.mark.asyncio
async def test_llm_empty_context(settings_no_key):
    llm = LLMClient(settings_no_key)
    tokens = []
    async for token in llm.stream_answer("test query", ""):
        tokens.append(token)
    assert len(tokens) > 0
