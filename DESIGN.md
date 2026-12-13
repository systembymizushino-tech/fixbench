# Task design and calibration notes

FixBench tasks are calibrated against a real model: `python -m harness calibrate` gives the model exactly what a
solver gets (ticket, logs, the whole codebase and visible tests), applies the files it returns, and lets the hidden
tests decide. Every answer is saved in `calibration/attempts/`, so each pass or failure can be reviewed.

Tiers are set by measured pass rate with `gemini-3.5-flash-lite` (3 or more valid attempts):
easy 67% or more, medium 34 to 66%, hard 33% or less. Answers that are not valid JSON are excluded as harness
problems, not counted as task failures.

## Current set

| Task | Category | Designed as | Pass rate | Tier |
|---|---|---|---|---|
| T001 | Bug trace (pricing boundary) | easy | 6/6 | easy |
| T002 | Bug trace (error-path cleanup) | medium | 0/3 | hard |
| T003 | Bug trace (id reuse after restart) | hard | 1/4 | hard |
| T004 | Integration (payment recovery job) | hard | 4/4 | easy |
| T005 | Configuration (environment variable name) | medium | 0/3 | hard |
| T006 | CI (test-order dependent failure) | medium | 3/3 | easy |
| T007 | Integration (webhook signatures) | hard | 1/3 | hard |
| T008 | Configuration (flag cached for the process lifetime) | medium | 2/3 | medium |
| T009 | Observability (alert window units) | medium | 3/3 | easy |
| T010 | Integration (pagination parameter) | medium | 3/3 | easy |

## Calibration history

**Round 1 (T001 to T004, original versions).** 3/3, 1/3, 3/3, 3/3. A frontier model had also solved all 18
attempts on T001 to T003 in the Judge Reliability Study. Conclusion: with 8 small files in view, any one-line fault
stands out.

**Round 2 (service grown to 15 modules, T004 redesigned, T005 to T008 added, noise added to T003).** T003 dropped to
1/3 and T007 landed at 1/3; T004, T005, T006 and T008 were still 3/3. Red herrings in the logs (SMTP timeouts, an
outage alert, payment retry warnings) did not distract the model, because it reads the code before trusting the logs.

**Round 3 (subtler faults for T004, T005, T006, T008).**
- T004: the recovery job passes a per-run idempotency key that looks deliberate. Still 3/3.
- T005: the URL environment variable name is misspelled by one letter. 0/3.
- T006: the cache dict is a class attribute instead of an instance attribute. Still 3/3.
- T008: the flag parser is correct but the notifier reads the flag once at startup. Still 3/3.

**Round 4 (T008 redesigned, T009 and T010 added).**
- T008: the parser and notifier are correct; an `lru_cache` added "for performance" freezes process-level flag
  lookups, while the injected-env path that tests use is not cached. 2/3: the medium tier the set was missing.
- T009 (observability): the alert never pages during an outage because the rolling window compares seconds with
  milliseconds. 3/3.
- T010 (integration): reconciliation paginates with `after` instead of the provider's `starting_after`. 3/3.

## What the calibration showed

- **Code shape matters more than log noise.** Faults that look wrong next to similar correct code (a call with a
  different argument than its sibling, a class attribute next to instance attributes, a value cached in `__init__`)
  are found every time. Faults the model has to verify character by character (T005) or reason about across
  state over time (T003) are not.
- **Right diagnosis, wrong fix.** In T002 the model explained the stock leak correctly every time, then "fixed" the
  ticket by adding the expired coupon to the config. In T005 it named the misspelled variable correctly, then returned
  the file with the typo still in it. Hidden tests catch both; a reviewer reading only the explanation would not.
- **Right fix plus an unrequested change.** In T008's failed attempt the model removed the cache correctly, then
  also rewrote `notifications.py` and broke behaviour the hidden tests check.
- **Rubric wrong-fix lists predicted real failures.** The T002 failure matches a symptom-only fix the rubric lists.

## Next round

Current spread: 5 easy, 1 medium, 4 hard. Make T004, T006, T009 or T010 medium or hard without making them unfair: spread the fault over two files so that each piece looks
reasonable on its own, and require a fix whose second half is only implied by the ticket (for example, backfilling
data already damaged). Re-calibrate with a second model to check that the tiers are not specific to one model.
