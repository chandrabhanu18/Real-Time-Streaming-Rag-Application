import pytest

from core.config import Settings


def test_settings_defaults():
    settings = Settings(
        openai_api_key="test-key",
        redis_host="localhost",
        redis_port=6379,
    )
    assert settings.app_name == "Realtime Streaming RAG"
    assert settings.llm_model == "gpt-4o-mini"
    assert settings.embedding_dim == 384


def test_redis_url_construction(monkeypatch):
    monkeypatch.setenv("REDIS_HOST", "myredis")
    monkeypatch.setenv("REDIS_PORT", "6380")
    monkeypatch.setenv("REDIS_DB", "1")

    settings = Settings(openai_api_key="test-key")
    assert settings.redis_url == "redis://myredis:6380/1"


def test_settings_from_env(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "env-key")
    monkeypatch.setenv("LLM_MODEL", "gpt-4")
    monkeypatch.setenv("REDIS_HOST", "env-host")

    settings = Settings()
    assert settings.openai_api_key == "env-key"
    assert settings.llm_model == "gpt-4"
    assert settings.redis_host == "env-host"
