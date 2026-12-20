"""Run the API on http://localhost:8000 without AWS (development only, data is in memory).

Set JWT_SECRET and DEMO_ACCESS_CODE first. AI_MODE=mock avoids Bedrock.
"""
import logging
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from common import config
from common.depots import DEPOTS
from common.store import Put, store
from common.timeutil import now
from core.handler import handler as core_handler
from core.ops_handler import handler as ops_handler
from ai.handler import handler as ai_handler
from allocation.handler import handler as allocation_handler


def pick(path):
    if path.startswith("/api/v1/ai/"):
        return ai_handler
    if path == "/api/v1/allocations/simulate":
        return allocation_handler
    if path.startswith(("/api/v1/deliveries", "/api/v1/analytics", "/api/v1/map")):
        return ops_handler
    return core_handler

# Section 11.4 stock, loaded into memory only. Maps-Ops' seed script covers AWS.
STOCK = {"BLANKETS": (40, 30, 20), "WINTER_CLOTHES": (25, 15, 10), "FOOD": (60, 40, 30)}


def load_inventory():
    records = [(resource, depot, quantity) for resource, amounts in STOCK.items()
               for depot, quantity in zip(DEPOTS, amounts)]
    store().transact([Put("inventory", {
        "inventory_id": f"INV-{n:04d}", "resource_type": resource, "depot_id": depot, **DEPOTS[depot],
        "quantity_available": quantity, "version": 1, "created_at": now(), "updated_at": now(),
    }) for n, (resource, depot, quantity) in enumerate(records, 1)])


class Handler(BaseHTTPRequestHandler):
    def _dispatch(self):
        url = urlsplit(self.path)
        length = int(self.headers.get("Content-Length") or 0)
        response = pick(url.path)({
            "httpMethod": self.command,
            "path": url.path,
            "queryStringParameters": dict(parse_qsl(url.query)) or None,
            "headers": dict(self.headers.items()),
            "body": self.rfile.read(length).decode("utf-8", "replace") if length else None,
        })
        self.send_response(response["statusCode"])
        for key, value in response["headers"].items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(response["body"].encode())

    do_GET = do_POST = do_PATCH = do_OPTIONS = _dispatch


if __name__ == "__main__":
    logging.basicConfig()
    config.jwt_secret(), config.demo_access_code()  # fail early if unset
    load_inventory()
    print("WarmLink API on http://localhost:8000/api/v1")
    ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
