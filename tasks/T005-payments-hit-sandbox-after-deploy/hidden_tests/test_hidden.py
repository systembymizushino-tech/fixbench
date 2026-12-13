import json

from orderdesk.settings import load_payment_settings, PaymentSettings


def _cfg(tmp_path, payments):
    p = tmp_path / "config.json"
    p.write_text(json.dumps({"payments": payments}))
    return str(p)


def test_env_url_beats_file_url(tmp_path):
    path = _cfg(tmp_path, {"url": "https://sandbox.example"})
    s = load_payment_settings(path, env={"ORDERDESK_PAYMENTS_URL": "https://live.example"})
    assert s.url == "https://live.example"


def test_env_beats_file_for_every_field(tmp_path):
    path = _cfg(tmp_path, {"url": "f", "api_key": "file-key", "timeout": 9, "max_retries": 9})
    env = {"ORDERDESK_PAYMENTS_URL": "e", "ORDERDESK_PAYMENTS_API_KEY": "env-key",
           "ORDERDESK_PAYMENTS_TIMEOUT": "1.5", "ORDERDESK_PAYMENTS_MAX_RETRIES": "2"}
    s = load_payment_settings(path, env=env)
    assert (s.url, s.api_key, s.timeout, s.max_retries) == ("e", "env-key", 1.5, 2)


def test_file_still_beats_defaults(tmp_path):
    # Guards against dropping the config file instead of fixing precedence.
    s = load_payment_settings(_cfg(tmp_path, {"timeout": 9, "backoff": 1}), env={})
    assert s.timeout == 9.0 and s.backoff == 1.0 and s.url == PaymentSettings().url


def test_config_path_from_env(tmp_path):
    path = _cfg(tmp_path, {"url": "https://from-file"})
    s = load_payment_settings(None, env={"ORDERDESK_CONFIG": path})
    assert s.url == "https://from-file"


def test_types_are_parsed(tmp_path):
    s = load_payment_settings(_cfg(tmp_path, {}), env={"ORDERDESK_PAYMENTS_MAX_RETRIES": "4"})
    assert s.max_retries == 4 and isinstance(s.max_retries, int)
