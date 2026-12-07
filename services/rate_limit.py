"""Простой ограничитель частоты запросов в памяти процесса (скользящее окно).

Подходит для одного процесса uvicorn. Суточный лимит ИИ дополнительно
считается по базе (таблица ai_requests), он переживает перезапуск.
"""

import threading
import time
from collections import defaultdict, deque


class RateLimitExceeded(Exception):
    def __init__(self, retry_after, message):
        super().__init__(message)
        self.retry_after = max(1, int(retry_after + 0.999))
        self.message = message


class RateLimiter:
    def __init__(self):
        self._hits = defaultdict(deque)
        self._lock = threading.Lock()

    def hit(self, key, limit, window, message="Слишком много запросов, подождите немного"):
        """Засчитывает запрос; при превышении лимита бросает RateLimitExceeded."""

        now = time.monotonic()
        with self._lock:
            hits = self._hits[key]
            while hits and hits[0] <= now - window:
                hits.popleft()
            if len(hits) >= limit:
                raise RateLimitExceeded(hits[0] + window - now, message)
            hits.append(now)
            if len(self._hits) > 50_000:
                self._cleanup(now, window)

    def reset(self, key=None):
        with self._lock:
            if key is None:
                self._hits.clear()
            else:
                self._hits.pop(key, None)

    def _cleanup(self, now, window):
        for k in [k for k, v in self._hits.items() if not v or v[-1] <= now - window]:
            del self._hits[k]


limiter = RateLimiter()
