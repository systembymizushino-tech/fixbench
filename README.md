# FixBench

An executable benchmark for AI bug-fixing agents. Each task gives the solver a small Python service (orders,
inventory, pricing, storage, cart quotes, notifications, a payment-provider integration, a payment
recovery job, provider webhooks and feature flags) with an injected fault, the service and alert logs
from when it failed, and a short support ticket. The solver must find the root
cause and write a fix. **Hidden tests** decide whether the fix is correct, so a fix that only looks right is
not counted.

## Tasks

| ID | Difficulty | Fault type | Log lines | Files to trace |
|---|---|---|---|---|
| T001 | easy | off-by-one comparison | 240 | 1 |
| T002 | medium | missing cleanup on error path | 562 | 2 |
| T003 | hard | id counter seeded from count instead of max id | 1146 | 2 |
| T004 | hard | idempotency key dropped by a background job (integration) | 2953 | 4 |
| T005 | medium | configuration precedence (file overrides environment) | 2782 | 2 |
| T006 | medium | shared module-level cache leaks state between instances (test-order dependent) | 90 | 2 |
| T007 | hard | webhook signature verified over re-serialised JSON instead of the raw body (integration) | 1531 | 2 |
| T008 | medium | feature-flag parser treats an undocumented-as-false value as true (configuration) | 2914 | 2 |

Difficulty is calibrated on three things: how much log there is to read, how directly the log points at the
fault, and how many files have to be traced to find it.

## Layout

```
service/orderdesk/     clean reference service (orders, inventory, pricing, JSON storage)
service/tests/         visible tests and fake_provider.py, an in-process fake of the payment provider
tasks/TXXX-name/
  task.json            id, title, difficulty, prompt shown to the solver, calibration fields
  broken/              files overlaid on the service to inject the fault
  logs/app.log         real output of the broken service, produced by scenario.py
  scenario.py          workload that generates the log
  hidden_tests/        tests that decide if a fix is correct (never shown to the solver)
  rubric.md            root cause, scoring rubric, known plausible-but-wrong fixes
harness/               build / score / validate / gen-logs
```

The reference fix for every task is the clean file in `service/orderdesk/`.

## Usage

Requires Python 3.10+ and pytest (`pip install -r requirements.txt`).

```bash
python -m harness list
python -m harness build T002 --out work/T002     # solver workspace: broken code, logs, TASK.md
# ...fix the code in work/T002/orderdesk...
python -m harness score T002 --workspace work/T002
python -m harness validate                       # check every task is sound
```

`validate` checks, for each task, that:
1. the hidden tests fail on the broken code (the fault is detectable),
2. the visible tests still pass on the broken code (the fault is not trivially exposed),
3. the reference fix passes every hidden and visible test (the task is solvable),
4. a non-empty log exists.

It runs in CI on every push (`.github/workflows/validate.yml`).

## Difficulty calibration

A task is only useful if it challenges a capable model. `calibrate` gives an LLM exactly what a solver sees
(ticket, logs, code, visible tests), applies the files it returns, and lets the hidden tests decide:

```bash
python -m harness calibrate T004 --attempts 3      # needs GEMINI_API_KEY; Windows: double-click calibrate.bat
python -m harness calibration-report               # pass rate per task and model
```

Results accumulate in `calibration/results.jsonl`. A task whose pass rate is above its tier's target gets more log
noise, more ambiguity or a subtler fault, and is calibrated again.

## Docker

```bash
docker build -t fixbench .
docker run --rm fixbench validate
docker run --rm -v "$PWD/work:/work" fixbench build T004 --out /work/T004
```

CI validates every task both directly and inside the container.

## Adding a task

1. Copy a service file into `tasks/TXXX-name/broken/orderdesk/` and inject one realistic fault.
2. Write `hidden_tests/test_hidden.py`: at least one test that fails on the fault, plus tests that reject the
   obvious wrong fixes (see the rubrics).
3. Write `scenario.py` to drive traffic that triggers the fault, then run `python -m harness gen-logs TXXX`.
4. Write `task.json` (the prompt describes symptoms only, never the cause) and `rubric.md`.
5. `python -m harness validate TXXX`.
