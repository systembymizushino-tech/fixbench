import pytest

from orderdesk.flags import is_enabled

V = "ORDERDESK_FLAG_MARKETING_EMAILS"


@pytest.mark.parametrize("raw", ["off", "OFF", "Off ", "0", "false", "False", " no"])
def test_documented_off_values_disable(raw):
    assert is_enabled("marketing_emails", env={V: raw}) is False


@pytest.mark.parametrize("raw", ["on", "ON", "1", "true", "Yes"])
def test_documented_on_values_enable(raw):
    # Guards against inverting the logic or hard-disabling the flag.
    assert is_enabled("marketing_emails", env={V: raw}) is True


@pytest.mark.parametrize("raw", ["disabled", "nope", "", "2"])
def test_unknown_values_fall_back_to_default(raw):
    assert is_enabled("marketing_emails", env={V: raw}) is False


def test_unset_uses_default():
    assert is_enabled("marketing_emails", env={}) is False


def test_marketing_email_not_sent_when_off():
    from orderdesk.notifications import EmailNotifier
    from types import SimpleNamespace
    sent = []
    n = EmailNotifier(lambda to, subject, body: sent.append(subject), env={V: "off"})
    n.receipt("C-1", SimpleNamespace(order_id=1, total="10.00"), "ch_1")
    assert sent == ["Receipt for order 1"]
