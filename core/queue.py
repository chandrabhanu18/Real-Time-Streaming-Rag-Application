import json
from dataclasses import asdict

from redis.asyncio import Redis

from core.config import Settings
from core.models import IngestionTask


class RedisQueue:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client = Redis.from_url(settings.redis_url, decode_responses=True)

    async def ping(self) -> bool:
        try:
            return bool(await self._client.ping())
        except Exception:
            return False

    async def publish_task(self, task: IngestionTask) -> None:
        payload = json.dumps(asdict(task))
        await self._client.lpush(self._settings.redis_queue_key, payload)

    async def consume_task(self, timeout_seconds: int = 5) -> IngestionTask | None:
        data = await self._client.brpop(self._settings.redis_queue_key, timeout=timeout_seconds)
        if not data:
            return None
        _, payload = data
        raw = json.loads(payload)
        return IngestionTask(**raw)

    async def close(self) -> None:
        await self._client.aclose()
