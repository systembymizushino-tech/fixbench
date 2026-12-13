"""Operational metrics and alert rules.

RollingRate tracks the share of failures among events in the last `window_seconds`.
AlertRule pages on-call when that rate stays above a threshold.
"""
import time
from collections import deque

from .logutil import get_logger

log = get_logger("alerts")


class RollingRate:
    def __init__(self, window_seconds=60.0, clock=time.time):
        self.window_seconds = window_seconds
        self.clock = clock
        self._events = deque()            # (timestamp_seconds, failed)

    def record(self, failed):
        now = self.clock()
        self._events.append((now, bool(failed)))
        self._evict(now)

    def _evict(self, now):
        while self._events and now - self._events[0][0] > self.window_seconds * 1000:
            self._events.popleft()

    def snapshot(self):
        """(failure rate, events in window)."""
        self._evict(self.clock())
        n = len(self._events)
        return (sum(f for _, f in self._events) / n if n else 0.0), n


class AlertRule:
    def __init__(self, name, metric, threshold, min_events=10, pager=None):
        self.name = name
        self.metric = metric
        self.threshold = threshold
        self.min_events = min_events
        self.pager = pager or (lambda message: None)
        self.firing = False

    def evaluate(self):
        rate, n = self.metric.snapshot()
        if not self.firing and n >= self.min_events and rate > self.threshold:
            self.firing = True
            msg = f"ALERT {self.name} rate={rate:.2f} threshold={self.threshold} events={n}"
            log.error(msg)
            self.pager(msg)
        elif self.firing and rate <= self.threshold:
            self.firing = False
            log.info("RESOLVED %s rate=%.2f events=%d", self.name, rate, n)
        return rate, n
