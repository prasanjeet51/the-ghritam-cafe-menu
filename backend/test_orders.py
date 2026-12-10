import concurrent.futures
from pathlib import Path
import tempfile
import unittest

from cafe_hands import Orders, OrderError


class OrderTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.service = Orders(Path(self.directory.name) / "orders.sqlite3")
        self.payload = dict(phone="+919999999999", customer_name="Test customer",
                            location=dict(latitude=26.12, longitude=85.39),
                            items=[dict(name="Maharaja Burger", quantity=2,
                                        spice="Mild", note="No onion")],
                            delivery_paise=3000)

    def tearDown(self):
        self.directory.cleanup()

    def test_payment_and_persistence(self):
        order = self.service.create(self.payload)
        self.assertEqual(order["grand_total_paise"], 25000)
        self.assertEqual(order["items"][0]["note"], "No onion")
        with self.assertRaises(OrderError):
            self.service.update(order["id"], dict(action="simulate_payment",
                                                 amount_paise=25000, reference="demo-1"))
        self.service.update(order["id"], dict(action="confirm"))
        with self.assertRaises(OrderError):
            self.service.update(order["id"], dict(action="simulate_payment",
                                                 amount_paise=24999, reference="demo-1"))
        self.assertEqual(self.service.get(order["id"])["stage"], "AWAITING_PAYMENT")
        self.service.update(order["id"], dict(action="simulate_payment",
                                             amount_paise=25000, reference="demo-1"))
        restored = Orders(self.service.path)
        self.assertEqual(restored.get(order["id"])["stage"], "PREPARING")
        with self.assertRaises(OrderError):
            restored.update(order["id"], dict(action="cancel"))

    def test_edit_requires_confirmation(self):
        order = self.service.create(self.payload)
        self.service.update(order["id"], dict(action="confirm"))
        edited = self.service.update(order["id"], dict(self.payload, action="edit",
                                                       delivery_paise=4000))
        self.assertEqual(edited["stage"], "SUMMARY_SHOWN")
        self.assertEqual(edited["grand_total_paise"], 26000)

    def test_concurrent_duplicate_order(self):
        def create(_):
            try:
                return self.service.create(self.payload)["id"]
            except OrderError:
                return None
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(create, range(2)))
        self.assertEqual(sum(result is not None for result in results), 1)

    def test_untrusted_prices_and_invalid_inputs(self):
        self.payload["items"][0]["unit_paise"] = 1
        order = self.service.create(self.payload)
        self.assertEqual(order["grand_total_paise"], 25000)
        self.service.update(order["id"], dict(action="cancel"))
        self.payload["items"][0]["quantity"] = True
        with self.assertRaises(OrderError):
            self.service.create(self.payload)
        self.payload["items"][0]["quantity"] = 1
        self.payload["location"]["latitude"] = float("nan")
        with self.assertRaises(OrderError):
            self.service.create(self.payload)

    def test_live_service_rejects_simulation(self):
        live = Orders(self.service.path, demo=False)
        order = live.create(self.payload)
        with self.assertRaises(OrderError):
            live.update(order["id"], dict(action="simulate_payment",
                                        amount_paise=25000, reference="demo"))


if __name__ == "__main__":
    unittest.main()
