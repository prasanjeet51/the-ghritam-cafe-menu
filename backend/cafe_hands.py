"""Local ordering foundation. Start with python backend/cafe_hands.py."""
import hmac
from contextlib import contextmanager
import json
import math
import os
from pathlib import Path
import re
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlencode, urlparse
from uuid import uuid4

ROOT = Path(__file__).resolve().parent.parent


class OrderError(ValueError):
    pass


def money(value):
    if type(value) is not int or value < 0:
        raise OrderError("Amounts must be nonnegative integer paise")
    return value


def text(value, limit):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise OrderError("Missing or invalid text field")
    return value.strip()


class Orders:
    def __init__(self, path, demo=True):
        self.path = path
        self.demo = demo
        source = (ROOT / "menu.html").read_text(encoding="utf-8")
        match = re.search(r"var ITEMS = (\[.*?\]);", source)
        self.menu = {item["name"]: item for item in json.loads(match[1])}
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS orders (
                    id TEXT PRIMARY KEY, phone TEXT NOT NULL, stage TEXT NOT NULL,
                    data TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP);
                CREATE UNIQUE INDEX IF NOT EXISTS one_open_order ON orders(phone)
                    WHERE stage NOT IN ('CANCELLED', 'DELIVERED');
                CREATE TABLE IF NOT EXISTS payment_receipts (
                    reference TEXT PRIMARY KEY, order_id TEXT NOT NULL UNIQUE);
            """)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def price_cart(self, lines):
        if not isinstance(lines, list) or not 1 <= len(lines) <= 100:
            raise OrderError("Supply 1 to 100 cart lines")
        result = []
        for line in lines:
            if not isinstance(line, dict):
                raise OrderError("Invalid cart line")
            item = self.menu.get(line.get("name"))
            qty = line.get("quantity")
            if not item or type(qty) is not int or not 1 <= qty <= 99:
                raise OrderError("Unknown item or invalid quantity")
            # These extras carry reference prices in menu.html and need owner approval.
            if line.get("addons"):
                raise OrderError("Custom add-on billing awaits owner price approval")
            spice = line.get("spice", "")
            note = line.get("note", "")
            if not isinstance(spice, str) or len(spice) > 40:
                raise OrderError("Invalid spice preference")
            if not isinstance(note, str) or len(note) > 300:
                raise OrderError("Invalid dish note")
            result.append(dict(name=item["name"], quantity=qty,
                               unit_paise=money(item["price"] * 100),
                               spice=spice, note=note))
        return result, sum(line["unit_paise"] * line["quantity"] for line in result)

    def summary(self, payload):
        lines, subtotal = self.price_cart(payload.get("items"))
        location = payload.get("location")
        if not isinstance(location, dict):
            raise OrderError("A location pin is required")
        for key, bound in (("latitude", 90), ("longitude", 180)):
            number = location.get(key)
            if type(number) not in (int, float) or not math.isfinite(number) or abs(number) > bound:
                raise OrderError("Invalid location pin")
        # Staff supplies a reviewed estimate in this local foundation.
        delivery = money(payload.get("delivery_paise"))
        return dict(customer_name=text(payload.get("customer_name"), 100),
                    location=location, items=lines, items_total_paise=subtotal,
                    delivery_paise=delivery, fare_source="estimate",
                    grand_total_paise=subtotal + delivery, demo=self.demo)

    def create(self, payload):
        phone = text(payload.get("phone"), 16)
        if not re.fullmatch(r"\+[1-9][0-9]{7,14}", phone):
            raise OrderError("Phone must include its country code")
        data = self.summary(payload)
        order_id = "GH-" + uuid4().hex[:16].upper()
        try:
            with self.connect() as db:
                db.execute("INSERT INTO orders(id,phone,stage,data) VALUES(?,?,?,?)",
                           (order_id, phone, "SUMMARY_SHOWN", json.dumps(data)))
        except sqlite3.IntegrityError as error:
            raise OrderError("This phone already has an open order") from error
        return self.get(order_id)

    @staticmethod
    def read(db, order_id):
        row = db.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
        if row is None:
            raise OrderError("Order not found")
        return dict(id=row["id"], phone=row["phone"], stage=row["stage"],
                    **json.loads(row["data"]))

    def get(self, order_id):
        with self.connect() as db:
            return self.read(db, order_id)

    def update(self, order_id, payload):
        action = payload.get("action")
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            order = self.read(db, order_id)
            stage = order["stage"]
            data = {key: value for key, value in order.items()
                    if key not in ("id", "phone", "stage")}
            if action == "edit" and stage in ("SUMMARY_SHOWN", "AWAITING_PAYMENT"):
                data = self.summary(payload)
                stage = "SUMMARY_SHOWN"
            elif action == "cancel" and stage in ("SUMMARY_SHOWN", "AWAITING_PAYMENT"):
                stage = "CANCELLED"
            elif action == "confirm" and stage == "SUMMARY_SHOWN":
                if self.demo:
                    data["payment_instruction"] = "Demo only. Simulate receipt using the API."
                else:
                    merchant = os.environ.get("CAFE_UPI_ID", "")
                    if not re.fullmatch(r"[A-Za-z0-9._-]+@[A-Za-z0-9.-]+", merchant):
                        raise OrderError("Configure the real merchant UPI ID first")
                    amount = data["grand_total_paise"]
                    data["upi_link"] = "upi://pay?" + urlencode(dict(
                        pa=merchant, pn="The Ghritam Cafe", am=f"{amount // 100}.{amount % 100:02}",
                        cu="INR", tn=order_id, tr=order_id))
                stage = "AWAITING_PAYMENT"
            elif action == "simulate_payment" and self.demo and stage == "AWAITING_PAYMENT":
                amount = money(payload.get("amount_paise"))
                if amount != data["grand_total_paise"]:
                    raise OrderError("Payment amount differs from the confirmed total")
                reference = text(payload.get("reference"), 100)
                try:
                    db.execute("INSERT INTO payment_receipts VALUES(?,?)", (reference, order_id))
                except sqlite3.IntegrityError as error:
                    raise OrderError("Receipt already used") from error
                stage = "PREPARING"
                data["payment_reference"] = reference
            elif action == "delivered" and self.demo and stage == "PREPARING":
                stage = "DELIVERED"
            else:
                raise OrderError("Action unavailable for this order stage or mode")
            db.execute("UPDATE orders SET stage=?,data=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",
                       (stage, json.dumps(data), order_id))
        return self.get(order_id)


def serve():
    token = os.environ.get("CAFE_API_TOKEN", "")
    if len(token) < 24:
        raise SystemExit("Set CAFE_API_TOKEN to a random secret of at least 24 characters")
    path = Path(os.environ.get("CAFE_DB", str(ROOT / "backend" / "orders.sqlite3")))
    service = Orders(path)  # This entry point deliberately runs the demo.

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass  # Avoid customer data in HTTP logs.

        def send_json(self, code, payload):
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/health":
                self.send_json(200, {"status": "ok", "mode": "demo"})
                return
            self.send_json(404, {"error": "Route not found"})

        def do_POST(self):
            if not hmac.compare_digest(self.headers.get("Authorization", ""), "Bearer " + token):
                self.send_json(401, {"error": "Authentication required"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 65536:
                    raise OrderError("Invalid request size")
                payload = json.loads(self.rfile.read(length))
                if not isinstance(payload, dict):
                    raise OrderError("JSON object required")
                route = urlparse(self.path).path
                if route == "/order/new":
                    result = service.create(payload)
                elif route == "/order/state":
                    result = service.get(text(payload.get("order_id"), 100))
                elif route == "/order/update":
                    result = service.update(text(payload.get("order_id"), 100), payload)
                else:
                    self.send_json(404, {"error": "Route not found"})
                    return
                self.send_json(200, result)
            except (ValueError, TypeError) as error:
                self.send_json(400, {"error": str(error)})
            except sqlite3.Error:
                self.send_json(503, {"error": "Storage unavailable. Contact staff."})

    server = ThreadingHTTPServer(("127.0.0.1", 8765), Handler)
    print("Demo API running at http://127.0.0.1:8765")
    server.serve_forever()


if __name__ == "__main__":
    serve()
