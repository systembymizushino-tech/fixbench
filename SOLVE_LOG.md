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
| T001 | 2026-12-13 | 5-10 min | 0 | The bulk-discount condition used `>` instead of `>=`, so orders of exactly 10 units were excluded although the policy says "10 or more". | 5/5 hidden, 23/23 visible: resolved | Fix: `qty > config.BULK_THRESHOLD` to `>=`. No regression test added. |
| T002 | | | | | | |
| T003 | | | | | | |
| T004 | 2026-12-13 | 10 min | 0 | The recovery job built a new idempotency key for every retry by appending the run number, so the provider treated each retry as a new payment and charged again. | 6/6 hidden, 23/23 visible: resolved | Fix: the recovery job uses the same order-specific key (`order-{id}`) on every retry. No regression test added. |
| T005 | | | | | | |
| T006 | | | | | | |
| T007 | | | | | | |
| T008 | | | | | | |
| T009 | | | | | | |
| T010 | | | | | | |

A task counts as solved for the CV line "Solved each task myself (N of 10)" when the hidden tests pass and the
solution page of the study guide was not read first.
