# T003 rubric: order id reuse after cancel + restart

**Root cause:** `OrderStore` seeds an in-memory `_next_id` from `len(self._orders) + 1` when it loads. After orders are
cancelled, `len` is smaller than the highest id, so after a restart new orders get ids that already exist and
`save` silently overwrites them. Ids must come from the highest existing id (or a persisted counter).

| Criterion | Points | Pass condition |
|---|---|---|
| Hidden tests | 6 | All hidden tests and all visible tests pass |
| Root cause named | 2 | Connects the cancels + `service restart` lines to the duplicated `order placed order_id=90/91` lines |
| Robust fix | 1 | Unique ids after cancel, with and without reload; existing ids unchanged |
| Regression test | 1 | Cancel, reload, place: no existing order overwritten |

## Plausible but wrong fixes
- `return len(self._orders) + 1` in `next_id`: worse, collides even without a restart.
- Refusing to overwrite in `save` (raise if id exists): stops data loss but orders now fail after a restart.
- Disabling cancellation: removes the trigger, not the bug.
