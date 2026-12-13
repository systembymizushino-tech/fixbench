# Solve log

Record of solving each task myself, from TASK.md and the logs only, before reading `rubric.md`, `hidden_tests/`,
the clean service file or the study guide's solution for that task. Hints from the study guide are allowed but must
be recorded in the Hints column, so the count on the CV stays honest.

How to attempt a task:

```
python -m harness build T001 --out work/T001
# read work/T001/TASK.md and logs/app.log, find the bug, edit work/T001/orderdesk/...
python -m harness score T001 --workspace work/T001
```

| Task | Date | Time taken | Hints used (0-3) | Root cause I found (one sentence) | Hidden tests | Notes |
|---|---|---|---|---|---|---|
| T001 | 2026-12-13 | 20 min | 0 | Incorrect comparison operator in the bulk-discount condition: the code used `>` (more than 10) instead of `>=` (10 or more), so customers ordering exactly 10 cables were excluded from the 5% bulk discount, although the policy says "10 or more". | 5/5 hidden, 23/23 visible: resolved | Fix: changed `qty > config.BULK_THRESHOLD` to `qty >= config.BULK_THRESHOLD`, correcting the boundary condition without changing the discount rate or pricing logic. No regression test added. |
| T002 | 2026-12-13 | 30 min | 0 | The expired coupon `DIWALI25` made pricing fail after inventory had already been reserved, and the reservation was never released. Three rejected orders reserved two keyboards each, exhausting all six units without completing any purchase. | 5/5 hidden, 23/23 visible: resolved | Fix: release the inventory inside `except PricingError`, which restores stock only when pricing fails. Adding the expired coupon would hide the problem, and `finally` would release stock even after successful orders. No regression test added. |
| T003 | | | | | | |
| T004 | 2026-12-13 | 20 min | 0 | The recovery job built a new idempotency key for every retry by appending the run number, so the provider treated each retry as a new payment and charged again. | 6/6 hidden, 23/23 visible: resolved | Fix: the recovery job uses the same order-specific key (`order-{id}`) on every retry. No regression test added. |
| T005 | | | | | | |
| T006 | 2026-12-13 | 25 min | 0 | `LineCache` kept its cache dict as a class attribute, shared by all instances. CI randomises test order, so an earlier test sometimes filled the shared cache before the quote test ran, giving 2 cache hits instead of 1: a failure in roughly half the runs, depending on order. Locally the fixed test order never exposed it. In production the impact is worse than a flaky test: two quote services with different catalogs would share one cache and could serve each other's prices. | 5/5 hidden, 23/23 visible: resolved | Fix: create the dict in `__init__` (`self._data = {}`) so each instance has independent state. No regression test added. |
| T007 | | | | | | |
| T008 | 2026-12-13 | 58 min | 0 | Environment-based feature flags were cached with `lru_cache`. The first lookup of the marketing flag was cached, so after the campaign was switched off and the environment changed, the old value kept being returned and marketing emails were still queued. The visible tests passed because they checked flags set before the first lookup, never a flag changed after it was cached. More precisely, the visible tests call `is_enabled(..., env={...})` with their own dictionary, which skips the cached function entirely; only calls without `env`, as production makes them, go through `lru_cache`, so the tests exercised a different code path from production. Reproduced by enabling the flag, checking it, switching it off and checking again: the stale value came back. | 8/8 hidden, 23/23 visible: resolved | Fix: removed the cache from the environment lookup so each check reads the current configuration. Lessons: do not cache configuration that is expected to change at runtime, and make sure tests exercise the same code path as production. No regression test added. |
| T009 | 2026-12-13 | 25 min | 0 | Unit mismatch in the rolling window in `metrics.py`: elapsed time in seconds was compared with `window_seconds * 1000`, so the 60-second window kept 60,000 seconds of events. The giveaway was `events_in_window` climbing to 2,317 in the log. Old successful payments diluted the failure rate to about 5-6% during the outage, below the 25% threshold, so on-call was never paged. | 5/5 hidden, 23/23 visible: resolved | Fix: compare against `window_seconds` directly; alert threshold and minimum event count unchanged. No regression test added. |
| T010 | 2026-12-13 | 28 min | 0 | Wrong pagination parameter: the code sent `after` instead of the documented `starting_after`. Invisible on day 1 (58 charges fit in one page of 100). From day 2 the provider silently ignored the unknown parameter and returned the first page again; the `seen` set found only duplicates and stopped, so only the first 100 charges were reconciled and later paid orders were flagged as unpaid. | 9/9 hidden, 23/23 visible: resolved | Fix: use `starting_after` with the last charge id of the previous page. Lesson: a successful HTTP response does not prove the request was understood; test pagination with more than one page. No regression test added. |

A task counts as solved for the CV line "Solved each task myself (N of 10)" when the hidden tests pass and the
solution page of the study guide was not read first.
