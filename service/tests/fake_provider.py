"""In-process fake of the payment provider, for tests and scenarios.

Behaves like the real API: charges are idempotent per Idempotency-Key. A script of
actions lets a test make individual requests fail (`default` may also be a function
returning the action, to simulate an outage window):

    "ok"               process and respond 200
    "503" / "429"      respond with that status, nothing processed
    "402"              decline
    "drop"             process the charge, then close the connection without a response
                       (what a client sees when a load balancer resets a slow request)

List API, as documented by the provider:
    GET /v1/charges?limit=<1..100>&starting_after=<charge id>
    -> {"data": [...], "has_more": bool}, oldest first. Unknown parameters are ignored.
"""
import itertools
import json
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class FakeProvider:
    def __init__(self, script=None, default="ok", id_prefix="ch_"):
        self.script = list(script or [])
        self.default = default
        self.charges = {}          # idempotency key -> charge record
        self.requests = []         # every request seen: (key, reference, action)
        self._ids = itertools.count(1001)
        self._lock = threading.Lock()
        provider = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                url = urllib.parse.urlparse(self.path)
                q = dict(urllib.parse.parse_qsl(url.query))
                with provider._lock:
                    items = list(provider.charges.values())
                limit = max(1, min(100, int(q.get("limit", 10))))
                start = 0
                if "starting_after" in q:
                    ids = [c["id"] for c in items]
                    start = ids.index(q["starting_after"]) + 1 if q["starting_after"] in ids else len(items)
                page = items[start:start + limit]
                data = json.dumps({"data": page, "has_more": start + limit < len(items)}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                key = self.headers.get("Idempotency-Key", "")
                with provider._lock:
                    if provider.script:
                        action = provider.script.pop(0)
                    else:
                        action = provider.default() if callable(provider.default) else provider.default
                    provider.requests.append((key, body.get("reference"), action))
                    if action in ("503", "429", "402"):
                        code, payload = int(action), {"error": action}
                    else:
                        if key not in provider.charges:
                            provider.charges[key] = {"id": f"{id_prefix}{next(provider._ids)}",
                                                     "amount": body["amount"],
                                                     "reference": body.get("reference")}
                        code, payload = 200, {"id": provider.charges[key]["id"], "status": "succeeded"}
                if action == "drop":
                    self.close_connection = True
                    self.connection.shutdown(2)
                    return
                data = json.dumps(payload).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"

    def __enter__(self):
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()

    def charges_for(self, reference):
        """Distinct charges the provider made for one order reference."""
        return [c for c in self.charges.values() if c["reference"] == reference]
