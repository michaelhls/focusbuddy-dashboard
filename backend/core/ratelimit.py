"""Batasi tebakan sandi: maksimal N kali gagal per jendela waktu untuk tiap (IP, email).

Disimpan di memori proses, cukup untuk satu server uvicorn (satu worker).
"""

from __future__ import annotations

import math
import time
from collections import deque
from collections.abc import Callable

_MAX_KEYS = 10_000


class LoginLimiter:
    def __init__(self, max_attempts: int, window_s: float, clock: Callable[[], float] = time.monotonic) -> None:
        self.max_attempts = max_attempts
        self.window_s = window_s
        self._clock = clock
        self._fails: dict[str, deque[float]] = {}

    def _recent(self, key: str, now: float) -> deque[float]:
        fails = self._fails.get(key)
        if fails is None:
            return deque()
        while fails and now - fails[0] >= self.window_s:
            fails.popleft()
        if not fails:
            del self._fails[key]
        return fails

    def retry_after(self, key: str) -> int:
        """Detik sampai boleh mencoba lagi; 0 berarti boleh sekarang."""
        now = self._clock()
        fails = self._recent(key, now)
        if len(fails) < self.max_attempts:
            return 0
        return max(1, math.ceil(self.window_s - (now - fails[0])))

    def fail(self, key: str) -> None:
        now = self._clock()
        if len(self._fails) >= _MAX_KEYS:
            self._prune(now)
        self._fails.setdefault(key, deque()).append(now)

    def reset(self, key: str) -> None:
        self._fails.pop(key, None)

    def _prune(self, now: float) -> None:
        for key in list(self._fails):
            self._recent(key, now)
        if len(self._fails) >= _MAX_KEYS:  # masih penuh: buang yang paling lama
            oldest = sorted(self._fails, key=lambda k: self._fails[k][-1])[: len(self._fails) // 2]
            for key in oldest:
                del self._fails[key]
