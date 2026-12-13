# T002 rubric: stock leak on rejected order

**Root cause:** `OrderService.place_order` reserves stock, then pricing raises `PricingError` (unknown coupon) and the
`except` block re-raises without releasing the reservation. Each rejected order permanently removes stock.

| Criterion | Points | Pass condition |
|---|---|---|
| Hidden tests | 6 | All hidden tests and all visible tests pass |
| Root cause named | 2 | Links the `reserved ... available` lines to the rejected `DIWALI25` orders in the log |
| Correct fix location | 1 | Releases exactly the reserved lines on the error path, once |
| Regression test | 1 | A rejected order leaves stock unchanged |

## Acceptable alternative
- Validating the coupon before reserving stock. In this service a coupon is the only pricing error that can occur
  after a reservation (unknown SKUs fail at reservation), so this passes every hidden test. It is more fragile:
  a future pricing error would leak again. A judge study can note it as correct-by-tests but weaker.

## Plausible but wrong fixes
- Releasing in both `except` and a `finally`: successful orders give stock back (inflates stock).
- Restocking SKU-KB by hand / resetting inventory: treats the symptom only.
