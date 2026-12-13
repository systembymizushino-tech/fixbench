# T005 rubric: payments go to the sandbox after a deploy

**Root cause:** `_ENV` in `settings.py` maps `url` to `ORDERDESK_PAYMENT_URL` (missing S), while the documented
naming rule and the variable ops set is `ORDERDESK_PAYMENTS_URL`. The environment URL is ignored, so the committed
`config.json` sandbox URL wins; the API key and timeout overrides work, which hides the problem. Before the deploy
production read a prod-only file, so the bug was latent. Fix: correct the variable name.

| Criterion | Points | Pass condition |
|---|---|---|
| Hidden tests | 6 | All hidden and visible tests pass |
| Root cause named | 2 | Connects the deploy, `ch_test_` charge ids after it, and the ignored URL variable; not the SMTP alerts |
| Correct fix | 1 | Environment beats file for every field; file still beats defaults |
| Regression test | 1 | A test where file and environment disagree |

## Plausible but wrong fixes
- Editing `config.json` to the live URL: leaks production settings into dev and breaks again on the next difference.
- Swapping file and environment precedence: already correct; changes nothing.
- Ignoring the config file entirely: caught by `test_file_still_beats_defaults` and `test_config_path_from_env`.
- Chasing the SMTP alert, the red herring the ticket mentions.

## Difficulty design
- The symptom is a business report, not an error: every checkout "succeeds".
- The timeout override visibly works after the deploy (3.0s), which suggests environment handling is fine.
- The only direct evidence is the charge id prefix changing from `ch_live_` to `ch_test_` after the deploy line,
  among cart-quote noise and SMTP warnings.
