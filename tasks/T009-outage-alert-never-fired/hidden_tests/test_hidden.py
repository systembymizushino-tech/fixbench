from orderdesk.metrics import RollingRate, AlertRule


def _setup(threshold=0.25, min_events=10):
    now = [0.0]
    m = RollingRate(60, clock=lambda: now[0])
    paged = []
    return now, m, AlertRule("payments_error_rate", m, threshold, min_events, pager=paged.append), paged


def test_old_events_leave_the_window():
    now, m, _, _ = _setup()
    for _ in range(10):
        now[0] += 1
        m.record(failed=True)
    now[0] += 120
    for _ in range(10):
        now[0] += 1
        m.record(failed=False)
    assert m.snapshot() == (0.0, 10)


def test_outage_after_long_healthy_period_pages():
    now, m, rule, paged = _setup()
    for _ in range(3600):                 # an hour of healthy traffic, one checkout a second
        now[0] += 1
        m.record(failed=False)
    for i in range(60):                   # a minute in which most payments fail
        now[0] += 1
        m.record(failed=i % 3 != 0)
    rule.evaluate()
    assert rule.firing and len(paged) == 1


def test_alert_resolves_after_recovery():
    now, m, rule, _ = _setup()
    for _ in range(30):
        now[0] += 1
        m.record(failed=True)
    rule.evaluate()
    for _ in range(90):
        now[0] += 1
        m.record(failed=False)
    rule.evaluate()
    assert not rule.firing


def test_normal_error_rate_does_not_page():
    # Guards against "fixing" it by lowering the threshold or minimum event count.
    now, m, rule, paged = _setup()
    for i in range(600):
        now[0] += 1
        m.record(failed=i % 25 == 0)      # 4% errors
        rule.evaluate()
    assert paged == []


def test_min_events_respected():
    now, m, rule, paged = _setup()
    for _ in range(3):
        now[0] += 1
        m.record(failed=True)
    rule.evaluate()
    assert paged == []
