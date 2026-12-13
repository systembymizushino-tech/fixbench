# T008 rubric: marketing emails after the flag was switched off

**Root cause:** `flags.is_enabled` returns `value not in ("0", "false", "no")`, so `off` (documented in the module
docstring as a false value, and what ops used) counts as enabled, and so does any typo. Fix: accept only the
documented true and false sets; log anything else and use the flag's default.

| Criterion | Points | Pass condition |
|---|---|---|
| Hidden tests | 6 | All hidden and visible tests pass |
| Root cause named | 2 | Links the `config change ... =off` line to marketing emails continuing; identifies the parser, not the reload |
| Correct fix | 1 | All documented values work, case and whitespace insensitive; unknown values fall back to the default with a warning |
| Regression test | 1 | `off` disables the flag |

## Plausible but wrong fixes
- Adding only `"off"` to the false list: unknown values such as `disabled` still enable a compliance-sensitive feature. Caught by `test_unknown_values_fall_back_to_default`.
- Hard-disabling marketing emails or deleting the feature: caught by `test_documented_on_values_enable`.
- Investigating the reload or the SMTP failures (red herrings).
