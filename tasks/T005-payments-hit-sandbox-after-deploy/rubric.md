# T005 rubric: payments go to the sandbox after a deploy

**Root cause:** `load_payment_settings` applies environment variables first and then the JSON file, so values in the
committed `config.json` (sandbox URL and test key) override the live settings operations put in the environment. The
module docstring states the intended order: defaults, then file, then environment. Before the deploy production
read a prod-only file, so the bug was latent. Fix: apply the file first, then environment overrides.

| Criterion | Points | Pass condition |
|---|---|---|
| Hidden tests | 6 | All hidden and visible tests pass |
| Root cause named | 2 | Connects the deploy, `ch_test_` charge ids after it, and file-over-env precedence; not the SMTP alerts |
| Correct fix | 1 | Environment beats file for every field; file still beats defaults |
| Regression test | 1 | A test where file and environment disagree |

## Plausible but wrong fixes
- Editing `config.json` to the live URL: leaks production settings into dev and breaks again on the next difference.
- Ignoring the config file entirely: caught by `test_file_still_beats_defaults` and `test_config_path_from_env`.
- Overriding only `url`: the test API key still wins. Caught by `test_env_beats_file_for_every_field`.
- Chasing the SMTP alert, the red herring the ticket mentions.

## Difficulty design
- The symptom is a business report, not an error: every checkout "succeeds".
- The only direct evidence is the charge id prefix changing from `ch_live_` to `ch_test_` after the deploy line,
  among cart-quote noise and SMTP warnings.
