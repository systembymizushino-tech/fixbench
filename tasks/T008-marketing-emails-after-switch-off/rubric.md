# T008 rubric: marketing emails after the flag was switched off

**Root cause:** `EmailNotifier.__init__` evaluates the `marketing_emails` flag once and stores it in
`self.marketing`. Ops switched the flag off and reloaded configuration without a restart, but the long-lived notifier
never re-reads it. The flag parser in `flags.py` is correct and handles `off`. Fix: evaluate the flag when each
receipt is sent.

| Criterion | Points | Pass condition |
|---|---|---|
| Hidden tests | 6 | All hidden and visible tests pass |
| Root cause named | 2 | Rules out the parser (it accepts `off`) and identifies the value cached at construction |
| Correct fix | 1 | Flag read per send, from the injected env or the process environment |
| Regression test | 1 | Flag switched off after the notifier is created stops marketing emails |

## Plausible but wrong fixes
- Changing the flag parser: it already handles `off`; nothing changes.
- Hard-disabling marketing emails: caught by `test_switching_on_takes_effect_without_restart`.
- "Restart the service" as the fix: the ticket requires reload without restart.

## Difficulty design
- The natural first suspect, the parser, is correct and well tested.
- The bug is a design flaw (state captured too early), not a wrong line.
