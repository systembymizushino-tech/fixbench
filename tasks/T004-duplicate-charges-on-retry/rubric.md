# T004 rubric: duplicate charges after a provider outage

**Root cause:** during the outage, checkout's payment attempts reach the provider (which charges) but every response
is lost, so checkout leaves the order `payment_pending`. `PaymentRecoveryJob.run_once` later retries the payment but
passes `idempotency_key=f"order-{id}-recovery-{n}"`, a new key on every run (it looks like a deliberate choice
for tracing), so the provider treats it as a new payment and charges again. Checkout itself and `PaymentClient` are correct. Fix: the recovery job must pass the order's key
(`order-<id>`), the same one checkout used.

| Criterion | Points | Pass condition |
|---|---|---|
| Hidden tests | 6 | All hidden and visible tests pass |
| Root cause named | 2 | Locates the duplicate in the recovery job, not the client's retry loop; links outage, `payment_pending`, `recovering payment` and the reconciliation alerts |
| Correct fix | 1 | Recovery reuses the checkout key; retries and recovery both still work |
| Regression test | 1 | Checkout dropped after processing, then recovery: exactly one provider charge |

## Plausible but wrong fixes
- Changing `PaymentClient` (the noisy retry warnings point there): the client already reuses one key per call.
- Removing retries on dropped connections: caught by `test_client_still_retries_dropped_connections`.
- Cancelling pending orders instead of recovering them: customers who were charged lose their order. Caught by `test_recovery_still_charges_and_marks_paid`.
- A constant key: every recovered order maps to the first charge. Caught by `test_two_pending_orders_are_two_charges`.

## Difficulty design
- The fault is an argument that looks intentional, in a module the logs mention only in INFO lines, while hundreds of WARNING
  lines from the payment client's retries, SMTP timeouts and an outage alert point elsewhere.
- Reading the client alone suggests it is correct, which it is; the solver has to follow the order through
  checkout, the pending state and the recovery job.
