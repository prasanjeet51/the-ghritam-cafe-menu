# Local ordering API

This Python standard-library demo reads prices directly from `menu.html` and stores orders in SQLite. Requires Python 3.10 or later. The existing customer website continues to send its cart to WhatsApp.

## Start in PowerShell

From the repository root, run the following. Keep the generated API token private.

```powershell
$env:CAFE_API_TOKEN = python -c "import secrets; print(secrets.token_urlsafe(32))"
python backend/cafe_hands.py
```

The API binds to localhost on port 8765 and starts in demo mode. Health is available at `GET /health`. Order routes require `Authorization: Bearer <CAFE_API_TOKEN>`.

In a second terminal, run the regression checks.

```powershell
python -m unittest discover -s backend -v
```

## Exercise an order

Use the token from the server terminal in your API client. Send JSON to `POST /order/new`.

```json
{
  "phone": "+919999999999",
  "customer_name": "Test customer",
  "location": {"latitude": 26.12, "longitude": 85.39},
  "items": [{"name": "Maharaja Burger", "quantity": 2, "spice": "Mild", "note": "No onion"}],
  "delivery_paise": 3000
}
```

The example coordinates and phone are test data. A staff-reviewed delivery estimate is supplied in integer paise. The example total is 25000 paise. Menu prices are recalculated by Python. Client-supplied prices are ignored.

Use the returned `id` as `order_id` in subsequent requests.

* `POST /order/state` with `order_id` returns the stored order.
* `POST /order/update` with `order_id` and `action: confirm` freezes the summary for payment.
* `action: simulate_payment` also needs `amount_paise` and a unique `reference`. Only the exact confirmed amount advances the demo to `PREPARING`.
* `action: edit` includes the full customer name, location, items and delivery estimate again. It returns the order to `SUMMARY_SHOWN` for fresh confirmation.
* `action: cancel` closes an unpaid order.
* `action: delivered` completes a preparing demo order.

One phone may have one open order. Receipt references are unique across orders. Transactions protect concurrent updates, and data survives a service restart. Back up the private SQLite database using SQLite backup tooling. Keep databases and tokens outside Git.

## Remaining launch work

This is the local ordering foundation. Live WhatsApp messaging, customer cart ingestion, payment receipt verification, Telegram alerts, delivery estimation, Rapido, watchdog scheduling, Sheets, ledger and retention still need implementation and integration testing.

The source marks several custom add-on prices as reference prices. The API rejects custom add-on billing until the owner approves a shared price configuration. The website's existing WhatsApp handoff preserves these selections for staff review.

Before live integrations, supply the approved merchant UPI ID, Meta application credentials and number migration plan, Telegram bot and staff chat IDs, pickup coordinates, delivery policy and hosting choice. Enter credentials through environment variables on the host. Screenshot or UTR submission alone must not authorize food preparation. Implement staff verification against an actual merchant receipt or a verified provider callback.

The `Orders` class includes exact-amount UPI link generation for a future live adapter when `demo=False` and `CAFE_UPI_ID` is configured. The HTTP entry point always runs demo mode and produces no payment link. Customer-facing checkout should be enabled after the live adapters and end-to-end acceptance tests pass.
