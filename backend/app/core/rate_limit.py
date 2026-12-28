"""Fixed-window rate limiting as a FastAPI dependency."""

import time

from fastapi import Request

from app.core.errors import RateLimitError
from app.core.security import hash_token
from app.utils.cache import get_cache


class RateLimit:
    """Limit calls per window, by session when a bearer token is sent and by client IP otherwise."""

    def __init__(self, scope: str, limit: int, window_seconds: int = 60) -> None:
        self.scope, self.limit, self.window = scope, limit, window_seconds

    def __call__(self, request: Request) -> None:
        authorization = request.headers.get("authorization")
        # Unverified tokens must not buy a fresh allowance on public endpoints such as login.
        if authorization and self.scope != "auth":
            identity = "t:" + hash_token(authorization)[:24]
        else:
            identity = "ip:" + (request.client.host if request.client else "unknown")
        window = int(time.time() // self.window)
        count = get_cache().increment(f"rl:{self.scope}:{identity}:{window}", self.window)
        if count > self.limit:
            raise RateLimitError("Too many requests. Wait a minute and try again.")
