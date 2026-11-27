"""Atomic Redis sliding window shared by workers and surviving restarts."""
import hashlib
import uuid
from fastapi import HTTPException
from app.config import settings
from app.redis_client import r

_WINDOW_SCRIPT = """
local clock = redis.call('TIME')
local now = tonumber(clock[1]) + tonumber(clock[2]) / 1000000
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now - 60)
if redis.call('ZCARD', KEYS[1]) >= tonumber(ARGV[1]) then
    local oldest = redis.call('ZRANGE', KEYS[1], 0, 0, 'WITHSCORES')
    return math.ceil(tonumber(oldest[2]) + 60 - now)
end
redis.call('ZADD', KEYS[1], now, ARGV[2])
redis.call('EXPIRE', KEYS[1], 60)
return 0
"""


def check_rate_limit(key: str) -> None:
    redis_key = 'rate_limit:' + hashlib.sha256(key.encode('utf-8')).hexdigest()
    retry = r.eval(_WINDOW_SCRIPT, 1, redis_key,
                   max(1, settings.rate_limit_per_minute), uuid.uuid4().hex)
    if retry:
        raise HTTPException(status_code=429, detail='Rate limit exceeded',
                            headers={'Retry-After': str(max(1, int(retry)))})
