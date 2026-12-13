"""Runtime settings: defaults, overridden by a JSON file, overridden by environment variables.

    ORDERDESK_CONFIG=/path/to/config.json
    ORDERDESK_PAYMENTS_URL, ORDERDESK_PAYMENTS_API_KEY,
    ORDERDESK_PAYMENTS_TIMEOUT, ORDERDESK_PAYMENTS_MAX_RETRIES
"""
import json
import os
from dataclasses import dataclass, fields


@dataclass
class PaymentSettings:
    url: str = "http://localhost:8099"
    api_key: str = ""
    timeout: float = 2.0          # seconds per HTTP attempt
    max_retries: int = 3          # attempts after the first one
    backoff: float = 0.2          # seconds, doubled after each retry


_ENV = {
    "url": "ORDERDESK_PAYMENTS_URL",
    "api_key": "ORDERDESK_PAYMENTS_API_KEY",
    "timeout": "ORDERDESK_PAYMENTS_TIMEOUT",
    "max_retries": "ORDERDESK_PAYMENTS_MAX_RETRIES",
}


def load_payment_settings(path=None, env=None):
    env = os.environ if env is None else env
    s = PaymentSettings()
    for name, var in _ENV.items():
        if var in env:
            typ = type(getattr(s, name))
            setattr(s, name, typ(env[var]))
    path = path or env.get("ORDERDESK_CONFIG")
    if path:
        with open(path) as f:
            data = json.load(f).get("payments", {})
        for fld in fields(s):
            if fld.name in data:
                setattr(s, fld.name, type(getattr(s, fld.name))(data[fld.name]))
    return s
