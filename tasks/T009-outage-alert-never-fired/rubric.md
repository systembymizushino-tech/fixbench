# T009 rubric: outage alert never fired

**Root cause:** `RollingRate._evict` compares the age of an event in seconds with `window_seconds * 1000`, so the
"60 second" window actually keeps about 16 hours of events. During the outage the failures are averaged with hours of
healthy checkouts and the failure share never reaches 25%. The monitoring log shows it: `events_in_window` grows all
day instead of staying around 10. Fix: compare with `window_seconds`.

| Criterion | Points | Pass condition |
|---|---|---|
| Hidden tests | 6 | All hidden and visible tests pass |
| Root cause named | 2 | Uses the growing `events_in_window` (or the diluted rate during the outage) to locate the window, not the threshold |
| Correct fix | 1 | Events older than the window are evicted; threshold and min events unchanged |
| Regression test | 1 | Long healthy period followed by a failing minute pages |

## Plausible but wrong fixes
- Lowering the threshold: pages too late and on normal traffic. Caught by `test_normal_error_rate_does_not_page`.
- Counting `payment_pending` orders instead: a new metric, not a fix for the broken window.
- Recording failures per retry attempt in the payment client: changes the metric's meaning; still diluted.

## Difficulty design
- The alert code (`AlertRule`) is correct and is where the ticket points; the fault is in the metric underneath.
- The visible test fires the alert with all events inside the window, so tests pass.
- The evidence is a number that should be stable but is not, in a log full of payment warnings.
