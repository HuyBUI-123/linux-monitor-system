"""Background sampler: collects snapshots on a fixed interval and keeps
the latest one (thread-safe) plus a rolling history buffer for the API.
"""

import threading
from collections import deque
from typing import Dict, Optional, Tuple

from .summary import build_esp32_summary, build_summary


class StatsHolder:
    """Thread-safe holder for the latest (snapshot, summary, esp32) triple."""

    def __init__(self):
        self._lock = threading.Lock()
        self._latest: Optional[Tuple[Dict, Dict, Dict]] = None

    def set(self, snapshot: Dict, summary: Dict, esp32_summary: Dict) -> None:
        with self._lock:
            self._latest = (snapshot, summary, esp32_summary)

    def get(self) -> Optional[Tuple[Dict, Dict, Dict]]:
        with self._lock:
            return self._latest


class HistoryBuffer:
    """Rolling buffer of recent summaries (the compact API shape)."""

    def __init__(self, maxlen: int = 900):
        self._deque: deque = deque(maxlen=maxlen)
        self._lock = threading.Lock()

    def append(self, summary: Dict) -> None:
        with self._lock:
            self._deque.append(summary)

    def as_list(self):
        with self._lock:
            return list(self._deque)


class Sampler(threading.Thread):
    """Daemon thread that collects a snapshot every `interval` seconds."""

    def __init__(self, collector, holder: StatsHolder, history: HistoryBuffer,
                 interval: float = 2.0):
        super().__init__(daemon=True)
        self.collector = collector
        self.holder = holder
        self.history = history
        self.interval = interval
        self._stop = threading.Event()

    def run(self) -> None:
        while not self._stop.is_set():
            try:
                snapshot = self.collector.collect()
                summary = build_summary(snapshot)
                esp32_summary = build_esp32_summary(snapshot)
            except Exception:
                # A failed collection must never kill the sampler.
                self._stop.wait(self.interval)
                continue
            self.holder.set(snapshot, summary, esp32_summary)
            self.history.append(summary)
            self._stop.wait(self.interval)

    def stop(self) -> None:
        self._stop.set()