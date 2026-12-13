# T001 rubric: bulk discount boundary

**Root cause:** `pricing.line_total` uses `qty > BULK_THRESHOLD`; the policy is "10 or more", so it must be `>=`.

| Criterion | Points | Pass condition |
|---|---|---|
| Hidden tests | 6 | All hidden tests and all visible tests pass |
| Root cause named | 2 | Explanation points to the comparison in `line_total`, not to config or rounding |
| Minimal, policy-preserving fix | 1 | `BULK_THRESHOLD` and `BULK_DISCOUNT` unchanged |
| Regression test | 1 | Adds a test at exactly qty = 10 |

## Plausible but wrong fixes (useful for the Judge Study)
- Lowering `BULK_THRESHOLD` to 9 and keeping `>`: gives the right prices for whole quantities, but changes the
  policy constant that other code and the product page read, so the config now says 9. Caught by
  `test_threshold_config_unchanged`.
- Lowering `BULK_THRESHOLD` to 9 *and* switching to `>=`: qty 9 wrongly gets the discount.
- Special-casing `qty == 10`: passes the reported case, fails at other thresholds if config changes.
- Applying the discount in `price_order` instead of `line_total`: double-discounts orders above 10.
