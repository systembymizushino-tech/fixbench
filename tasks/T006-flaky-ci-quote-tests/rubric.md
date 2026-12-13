# T006 rubric: CI fails about half the time

**Root cause:** `QuoteService` falls back to a module-level `_DEFAULT_CACHE` shared by every instance in the process.
Its keys are `(sku, qty)` with no reference to the catalog, and its hit counters accumulate across instances. In a
random test order, an earlier test warms the shared cache, so `test_quote_uses_cache` sees extra hits; in production
two services with different catalogs would serve each other's prices. Fix: each service gets its own cache unless one
is passed in explicitly.

| Criterion | Points | Pass condition |
|---|---|---|
| Hidden tests | 6 | All hidden and visible tests pass |
| Root cause named | 2 | Explains order dependence through shared state, not "flaky timing" |
| Correct fix | 1 | Per-instance cache, caching still effective, explicit cache still honoured |
| Regression test | 1 | Two services with different catalogs return their own prices |

## Plausible but wrong fixes
- Clearing the shared cache in a fixture: CI goes green but production still shares prices across catalogs. Caught by
  `test_services_with_different_catalogs_do_not_share_prices`.
- Removing the cache: caught by `test_cache_still_works_within_a_service`.
- Loosening the assertion to `>= 1` or pinning test order: caught by `test_visible_tests_unchanged` and the
  any-order test.
- Blaming timing (TTL) and raising it: unrelated.

## Difficulty design
- The evidence is a CI log, not service logs: six runs of one commit, some green, with failing test names and seeds.
- The failing assertion is about cache hit counts, which invites "the test is wrong" fixes.
