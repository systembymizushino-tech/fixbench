# T007 rubric: some refund webhooks rejected

**Root cause:** `WebhookHandler.handle` parses the body and re-serialises it with `json.dumps` before verifying the
HMAC. The provider signs the raw UTF-8 bytes it sent (`ensure_ascii=False`); `json.dumps` escapes non-ASCII
characters, so events whose payload contains names like "José" or "Zoë" fail verification on every retry. Fix:
verify the signature over the raw request body, then parse.

| Criterion | Points | Pass condition |
|---|---|---|
| Hidden tests | 6 | All hidden and visible tests pass |
| Root cause named | 2 | Notices that only some events fail on every retry, and that they carry non-ASCII names; rules out clock drift (failures say `bad signature`, not timestamp) |
| Correct fix | 1 | HMAC over the raw bytes; tolerance and secret checks unchanged |
| Regression test | 1 | Non-ASCII payload signed over raw bytes is accepted |

## Plausible but wrong fixes
- Widening the timestamp tolerance (the clock-drift red herring): failures are signature failures.
- `json.dumps(..., ensure_ascii=False)`: fixes these names but breaks if the provider changes whitespace. Caught by `test_compact_json_is_accepted`.
- Skipping verification or catching the error: caught by `test_wrong_secret_is_rejected` and `test_tampered_body_is_rejected`.

## Difficulty design
- Only about one event in five fails, and the log shows lengths, not bodies, so the non-ASCII pattern must be inferred.
- The ticket and ops logs offer clock drift as an explanation.
