"""Nightly reconciliation: compare the provider's charges with our paid orders.

Provider API (see tests/fake_provider.py):
    GET /v1/charges?limit=<n>&starting_after=<charge id>
    -> {"data": [charge, ...], "has_more": bool}
Pages are returned oldest first; pass the last id of a page as `starting_after` to get the next one.
"""
import json
import urllib.parse
import urllib.request

from .logutil import get_logger

log = get_logger("reconcile")

PAGE_SIZE = 100
MAX_PAGES = 1000


def fetch_all_charges(settings):
    charges, seen, after = [], set(), None
    for page in range(MAX_PAGES):
        params = {"limit": PAGE_SIZE}
        if after:
            params["starting_after"] = after
        req = urllib.request.Request(f"{settings.url.rstrip('/')}/v1/charges?{urllib.parse.urlencode(params)}",
                                     headers={"Authorization": f"Bearer {settings.api_key}"})
        with urllib.request.urlopen(req, timeout=settings.timeout) as r:
            body = json.load(r)
        new = [c for c in body["data"] if c["id"] not in seen]
        if not new:
            break
        for c in new:
            seen.add(c["id"])
        charges += new
        if not body["has_more"]:
            break
        after = body["data"][-1]["id"]
    log.info("fetched %d charges from provider in %d pages", len(charges), page + 1)
    return charges


def reconcile(store, settings):
    """Returns (orders paid but not charged, charges with no paid order)."""
    charges = fetch_all_charges(settings)
    charged = {c["reference"] for c in charges}
    paid = {f"order-{o.order_id}" for o in store.all() if o.status == "paid"}
    missing = sorted(paid - charged)
    orphan = sorted(charged - paid)
    log.info("reconciliation paid_orders=%d provider_charges=%d paid_but_not_charged=%d charged_but_not_paid=%d",
             len(paid), len(charges), len(missing), len(orphan))
    return missing, orphan
