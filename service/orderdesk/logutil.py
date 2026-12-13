"""Logging setup. A pluggable clock lets scenario scripts produce reproducible logs."""
import logging
import time

_clock = time.time


def set_clock(fn):
    """Replace the time source used in log timestamps (fn returns epoch seconds)."""
    global _clock
    _clock = fn


class _ClockFormatter(logging.Formatter):
    def formatTime(self, record, datefmt=None):
        t = _clock()
        return time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(t)) + f".{int((t % 1) * 1000):03d}"


def configure(path=None, level=logging.DEBUG):
    root = logging.getLogger("orderdesk")
    root.handlers.clear()
    root.setLevel(level)
    handler = logging.FileHandler(path, mode="w") if path else logging.StreamHandler()
    handler.setFormatter(_ClockFormatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s"))
    root.addHandler(handler)
    return root


def get_logger(name):
    return logging.getLogger(f"orderdesk.{name}")
