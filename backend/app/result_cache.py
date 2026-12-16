"""
Keeps recent analysis results in memory, so the same contract analyzed again shows the same report
and appears at once: the model's answers still vary slightly between runs (EXPERIMENTS.md,
Experiments 10-12).
Privacy: only masked results are kept (personal data replaced by placeholders such as [KİŞİ_1]),
nothing is written to disk, and entries are deleted after the time limit or when the server restarts.
"""
import hashlib
import threading
import time
from collections import OrderedDict


class ResultCache:
    def __init__(self, max_entries=50, ttl_seconds=3600, clock=time.monotonic):
        self.max_entries = max_entries
        self.ttl_seconds = ttl_seconds
        self.clock = clock
        self._entries = OrderedDict()  # key -> (time stored, value); the least recently used first
        self._lock = threading.Lock()  # requests can arrive at the same time

    @staticmethod
    def key(*parts):
        """A fingerprint of the masked text and of every setting that shapes the answer."""
        return hashlib.sha256("\x1f".join(str(part) for part in parts).encode("utf-8")).hexdigest()

    def get(self, key):
        with self._lock:
            self._drop_expired()
            if key not in self._entries:
                return None
            self._entries.move_to_end(key)  # just used: dropped last when the cache is full
            return self._entries[key][1]

    def put(self, key, value):
        with self._lock:
            self._drop_expired()
            self._entries[key] = (self.clock(), value)
            self._entries.move_to_end(key)
            while len(self._entries) > self.max_entries:
                self._entries.popitem(last=False)  # the least recently used

    def __len__(self):
        return len(self._entries)

    def _drop_expired(self):
        now = self.clock()
        for key in [k for k, (stored_at, _) in self._entries.items() if now - stored_at > self.ttl_seconds]:
            del self._entries[key]