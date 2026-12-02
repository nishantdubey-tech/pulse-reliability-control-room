import asyncio
import os
import secrets
import time
from collections import defaultdict, deque


class RateLimiter:
    """Per-tenant sliding window limiter; Redis is shared across API replicas."""

    def __init__(self):
        self.redis_url = os.getenv("REDIS_URL")
        if os.getenv("VERCEL") and not self.redis_url:
            raise RuntimeError("Set REDIS_URL to a shared Redis service in Vercel.")
        self.limit = int(os.getenv("EVENTS_PER_MINUTE", "60"))
        self.window = 60
        self._local = defaultdict(deque)
        self._lock = asyncio.Lock()
        self._redis = None
        if self.redis_url:
            from redis.asyncio import Redis
            self._redis = Redis.from_url(self.redis_url, decode_responses=True)

    async def allow(self, key: str) -> bool:
        if self._redis:
            script = """
            local now = tonumber(ARGV[1]); local cutoff = now - tonumber(ARGV[2]);
            redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', cutoff)
            local count = redis.call('ZCARD', KEYS[1])
            if count >= tonumber(ARGV[3]) then return 0 end
            redis.call('ZADD', KEYS[1], now, ARGV[4]);
            redis.call('EXPIRE', KEYS[1], tonumber(ARGV[2])); return 1
            """
            now = time.time()
            return bool(await self._redis.eval(script, 1, "pulse:rate:" + key, now, self.window, self.limit, secrets.token_urlsafe(18)))
        now = time.monotonic()
        async with self._lock:
            bucket = self._local[key]
            while bucket and bucket[0] <= now - self.window:
                bucket.popleft()
            if len(bucket) >= self.limit:
                return False
            bucket.append(now)
            return True

    async def ping(self) -> bool:
        if not self._redis:
            return True
        try:
            return bool(await self._redis.ping())
        except Exception:
            return False


limiter = RateLimiter()
