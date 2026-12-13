from types import SimpleNamespace

import pytest

from orderdesk.flags import is_enabled
from orderdesk.notifications import EmailNotifier

V = "ORDERDESK_FLAG_MARKETING_EMAILS"
ORDER = SimpleNamespace(order_id=1, total="10.00")


def _notifier(env):
    sent = []
    return EmailNotifier(lambda to, subject, body: sent.append(subject), env=env), sent


def test_switching_off_takes_effect_without_restart():
    env = {V: "on"}
    n, sent = _notifier(env)
    env[V] = "off"                       # config reload
    n.receipt("C-1", ORDER, "ch_1")
    assert sent == ["Receipt for order 1"]


def test_switching_on_takes_effect_without_restart():
    # Guards against hard-disabling the feature.
    env = {V: "off"}
    n, sent = _notifier(env)
    env[V] = "on"
    n.receipt("C-1", ORDER, "ch_1")
    assert len(sent) == 2


def test_reads_process_environment_by_default(monkeypatch):
    monkeypatch.setenv(V, "on")
    sent = []
    n = EmailNotifier(lambda to, subject, body: sent.append(subject))
    monkeypatch.setenv(V, "off")
    n.receipt("C-1", ORDER, "ch_1")
    assert sent == ["Receipt for order 1"]


@pytest.mark.parametrize("raw,expected", [("off", False), ("ON", True), (" no", False), ("bogus", False)])
def test_flag_parsing_unchanged(raw, expected):
    assert is_enabled("marketing_emails", env={V: raw}) is expected


def test_process_environment_change_is_seen(monkeypatch):
    monkeypatch.setenv(V, "on")
    assert is_enabled("marketing_emails") is True
    monkeypatch.setenv(V, "off")
    assert is_enabled("marketing_emails") is False
