# FixBench

An executable benchmark for AI bug-fixing agents. Each task gives the solver a small Python service (orders,
inventory, pricing, storage, cart quotes, notifications, a payment-provider integration, a payment
recovery job, provider webhooks and feature flags) with an injected fault, the service and alert logs
from when it failed, and a short support ticket. The solver must find the root
cause and write a fix. **Hidden tests** decide whether the fix is correct, so a fix that only looks right is
not counted.
Built with an AI coding assistant
****
## Tasks

| ID | Tier | Model pass rate | Fault type | Log lines |
|---|---|---|---|---|
| T001 | easy | 6/6 | off-by-one comparison | 240 |
| T002 | hard | 0/3 | missing cleanup on error path | 562 |
| T003 | hard | 1/4 | id counter seeded from count instead of max id | 1146 |
| T004 | easy | 4/4 | recovery job uses a per-run idempotency key (integration) | 2953 |
| T005 | hard | 0/3 | misspelled environment variable name (configuration) | 2782 |
| T006 | easy | 3/3 | cache storage declared as a class attribute, shared by every instance (test-order dependent) | 90 |
| T007 | hard | 1/3 | webhook signature verified over re-serialised JSON instead of the raw body (integration) | 1531 |
| T008 | medium | 2/3 | flag value cached for the life of the process, so config reloads never apply (configuration) | 2914 |
| T009 | easy | 3/3 | rolling window compares seconds with milliseconds, diluting the alert (observability) | 23402 |
| T010 | easy | 3/3 | list API paginated with a parameter the provider ignores (integration) | 2542 |

Tiers are measured, not guessed: each task's pass rate comes from `gemini-3.5-flash-lite` attempting it with the
same information a solver gets. See [DESIGN.md](DESIGN.md) for the calibration history and what each round changed.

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
