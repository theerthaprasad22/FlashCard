"""
In-memory rate limiter: max 5 PDF uploads per user per hour.

Mirrors the original Bucket4j configuration: a bucket of capacity 5 that
refills *intervally* — i.e. the whole capacity resets every hour, rather
than trickling back continuously.
"""
import threading
from datetime import datetime, timedelta
from time import monotonic
from uuid import UUID

from app.exceptions import RateLimitExceededException

CAPACITY = 5
REFILL_PERIOD = timedelta(hours=1)


class _Bucket:
    __slots__ = ("tokens", "last_refill")

    def __init__(self):
        self.tokens = CAPACITY
        self.last_refill = datetime.utcnow()


class DeckUploadRateLimiter:
    def __init__(self):
        self._buckets: dict[UUID, _Bucket] = {}
        self._lock = threading.Lock()

    def consume(self, user_id: UUID) -> None:
        with self._lock:
            bucket = self._buckets.setdefault(user_id, _Bucket())
            now = datetime.utcnow()
            if now - bucket.last_refill >= REFILL_PERIOD:
                bucket.tokens = CAPACITY
                bucket.last_refill = now

            if bucket.tokens <= 0:
                raise RateLimitExceededException(
                    "Upload limit reached: max 5 PDF uploads per hour. Please try again later."
                )
            bucket.tokens -= 1


rate_limiter = DeckUploadRateLimiter()


class StudyRateLimiter:
    def __init__(self):
        self._requests: dict[UUID, int] = {}
        self._minute = int(monotonic() // 60)
        self._lock = threading.Lock()

    def consume(self, user_id: UUID) -> None:
        with self._lock:
            minute = int(monotonic() // 60)
            if minute != self._minute:
                self._requests.clear()
                self._minute = minute
            count = self._requests.get(user_id, 0)
            if count >= 8:
                raise RateLimitExceededException("Study Lab limit reached. Try again in a minute.")
            self._requests[user_id] = count + 1


study_rate_limiter = StudyRateLimiter()
