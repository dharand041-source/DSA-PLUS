from fastapi import Request, status
from redis import Redis
from redis.exceptions import RedisError

from app.core.config import Settings
from app.core.exceptions import AppError

_ATOMIC_RATE_LIMIT_LUA = """
local current = redis.call('INCR', KEYS[1])
if current == 1 then
    redis.call('PEXPIRE', KEYS[1], ARGV[1])
end
local ttl = redis.call('PTTL', KEYS[1])
return {current, ttl}
"""


class RateLimitError(AppError):
    def __init__(self, retry_after_seconds: int) -> None:
        super().__init__(
            "Too many requests. Please try again later.",
            code="RATE_LIMIT_EXCEEDED",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        )
        self.retry_after_seconds = max(1, retry_after_seconds)


class RateLimiterUnavailableError(AppError):
    def __init__(self) -> None:
        super().__init__(
            "Authentication rate-limiting service is temporarily unavailable.",
            code="SERVICE_UNAVAILABLE",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )


def extract_client_ip(request: Request, settings: Settings) -> str:
    """Resolve client IP without trusting arbitrary X-Forwarded-For headers."""
    peer_ip = request.client.host if request.client and request.client.host else "unknown"
    if peer_ip in settings.trusted_proxy_ips:
        forwarded = request.headers.get("X-Forwarded-For", "")
        if forwarded:
            first_hop = forwarded.split(",")[0].strip()
            if first_hop:
                return first_hop
    return peer_ip


class RedisRateLimiter:
    """Atomic Redis rate limiter that fails closed when Redis is unavailable."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def check_and_increment(self, key: str, *, limit: int, window_seconds: int) -> None:
        client = Redis.from_url(
            self.settings.redis_url,
            socket_connect_timeout=self.settings.readiness_timeout_seconds,
            socket_timeout=self.settings.readiness_timeout_seconds,
        )
        try:
            result = client.eval(_ATOMIC_RATE_LIMIT_LUA, 1, key, int(window_seconds * 1000))
            count = int(result[0])
            ttl_ms = int(result[1])
        except RedisError as exc:
            raise RateLimiterUnavailableError() from exc
        finally:
            client.close()

        if count > limit:
            retry_after = max(1, (ttl_ms + 999) // 1000) if ttl_ms > 0 else window_seconds
            raise RateLimitError(retry_after)
