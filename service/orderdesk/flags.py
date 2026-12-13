"""Feature flags from the environment: ORDERDESK_FLAG_<NAME>.

Accepted values (case-insensitive): on/true/yes/1 and off/false/no/0.
Anything else is a configuration mistake: it is logged and the flag's default is used.
"""
import os

from .logutil import get_logger

log = get_logger("flags")

TRUE = {"1", "true", "yes", "on"}
FALSE = {"0", "false", "no", "off"}

DEFAULTS = {
    "marketing_emails": False,
}


def is_enabled(name, env=None):
    env = os.environ if env is None else env
    return _parse(name, env.get(f"ORDERDESK_FLAG_{name.upper()}"))


def _parse(name, raw):
    if raw is None:
        return DEFAULTS.get(name, False)
    value = raw.strip().lower()
    if value in TRUE:
        return True
    if value in FALSE:
        return False
    log.warning("invalid value for flag %s: %r; using default", name, raw)
    return DEFAULTS.get(name, False)
