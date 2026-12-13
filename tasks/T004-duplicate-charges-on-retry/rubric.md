# T004 rubric: duplicate charges on retry

**Root cause:** `PaymentClient.charge` computes an idempotency key (the checkout passes `order-<id>`), but the call
`self._post("/v1/charges", body)` drops it, so `_post` falls back to a fresh `uuid4()` on every attempt. When the
provider processes a charge and the connection is then reset, the retry arrives with a new key and the provider
charges again. Fix: pass `key` through to `_post` (and make `key` required there) so every attempt carries the same key.

| Criterion | Points | Pass condition |
|---|---|---|
| Hidden tests | 6 | All hidden and visible tests pass |
| Root cause named | 2 | Ties the `charge attempt N failed ... ConnectionResetError/RemoteDisconnected` lines to the reconciliation alerts, and explains that the retry used a new idempotency key |
| Correct fix | 1 | Same key on every attempt, taken from the caller; retries on 5xx and connection errors kept |
| Regression test | 1 | A dropped response followed by a retry produces exactly one provider charge |

## Plausible but wrong fixes
- Stop retrying connection errors: no duplicates, but every reset now fails a paid checkout (and the money may
  still have been taken). Caught by `test_connection_errors_are_still_retried`.
- Raise the timeout: resets are not timeouts, so duplicates continue.
- Generate one `uuid4()` per `charge()` call, ignoring the caller's key: fixes retries inside one call, but a
  checkout retried after a crash charges again. Caught by `test_repeated_charge_call_with_same_key_is_one_charge`.
- A constant key for all requests: every later order returns the first order's charge. Caught by
  `test_different_orders_are_different_charges`.
- Refunding duplicates in the reconciliation job: treats the symptom.
