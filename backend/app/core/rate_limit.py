from collections import defaultdict, deque
from threading import Lock
from time import monotonic

from fastapi import HTTPException, Request, status

WINDOW_SECONDS = 60
AUTH_REQUEST_LIMIT = 10
_requests: dict[str, deque[float]] = defaultdict(deque)
_lock = Lock()


def limit_auth_attempts(request: Request) -> None:
    """Limit registration and login attempts per client IP in this API process."""
    client_ip = request.client.host if request.client else "unknown"
    bucket_key = f"{client_ip}:{request.url.path}"
    now = monotonic()
    cutoff = now - WINDOW_SECONDS

    with _lock:
        if bucket_key not in _requests and len(_requests) >= 10_000:
            expired_keys = [key for key, values in _requests.items() if not values or values[-1] <= cutoff]
            for key in expired_keys:
                _requests.pop(key, None)
            if len(_requests) >= 10_000:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Authentication is temporarily busy. Try again shortly.",
                    headers={"Retry-After": str(WINDOW_SECONDS)},
                )

        bucket = _requests[bucket_key]
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= AUTH_REQUEST_LIMIT:
            retry_after = max(1, int(WINDOW_SECONDS - (now - bucket[0])))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many authentication attempts. Try again shortly.",
                headers={"Retry-After": str(retry_after)},
            )
        bucket.append(now)

