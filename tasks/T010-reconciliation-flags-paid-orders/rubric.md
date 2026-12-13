# T010 rubric: reconciliation flags paid orders

**Root cause:** `fetch_all_charges` asks for the next page with `after=<id>`, but the provider's API parameter is
`starting_after`. Unknown parameters are ignored, so the second request returns the first page again; the
"no new ids" guard then stops the loop. Reconciliation only ever sees the first 100 charges, which went unnoticed
while a day had fewer than 100 orders. Fix: use `starting_after`.

| Criterion | Points | Pass condition |
|---|---|---|
| Hidden tests | 6 | All hidden and visible tests pass |
| Root cause named | 2 | Notices `fetched 100 charges ... in 2 pages` capping at exactly 100 once volume passed 100 |
| Correct fix | 1 | Every charge fetched exactly once for any count, page size within the provider's limit |
| Regression test | 1 | More than one page of charges reconciles clean |

## Plausible but wrong fixes
- Raising `PAGE_SIZE` above the provider's cap of 100: still truncates. Caught by `test_page_size_not_inflated` and the 245-charge test.
- Removing the "no new ids" guard: the loop then requests the same page until `MAX_PAGES`.
- Treating it as a provider rate limit problem (the finance log mentions one).
