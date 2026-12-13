# T008 rubric: marketing emails after the flag was switched off

**Root cause:** `flags.is_enabled` sends process-level lookups (no explicit `env`) through `_from_process_env`, which
is wrapped in `functools.lru_cache` as a performance shortcut. The first lookup's value is kept for the life of the
process, so when ops switch the flag off and reload configuration without a restart, the notifier keeps sending
marketing emails. The parser handles `off` correctly, and lookups with an injected `env` (what the visible tests use)
are not cached, so tests pass. Fix: read the process environment on every call (it is cheap), or invalidate the
cache on reload.

| Criterion | Points | Pass condition |
|---|---|---|
| Hidden tests | 6 | All hidden and visible tests pass |
| Root cause named | 2 | Explains why tests pass but production does not: cached process-level lookups vs injected env |
| Correct fix | 1 | Process environment changes take effect without restart; parsing unchanged |
| Regression test | 1 | Flag switched off in the process environment after a first lookup is honoured |

## Plausible but wrong fixes
- Changing the parser or the notifier: both are correct.
- Hard-disabling marketing emails: caught by `test_switching_on_takes_effect_without_restart`.
- Restarting the service as the fix: the ticket requires reload without restart.

## Difficulty design
- The cache is a common, well-meant optimisation with a comment that justifies it.
- Code paths exercised by tests (explicit `env`) and by production (process environment) differ.
