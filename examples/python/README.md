# Python examples

Python 3.8 or later. Standard library only (`urllib`, `hmac`, `hashlib`).

| File | What it does |
|------|--------------|
| `platform_flow.py` | One Platform API order in Sandbox: create a seller and a buyer, verify the seller (Sandbox KYC), add a bank account, create the order, get the checkout link, pay it with test money, ship, release, read the balance, withdraw |
| `b2b_flow.py` | One B2B escrow milestone in Sandbox: counterparty, payout account, deal, activate, fund with test money, deliver, approve, release |
| `verify_webhook.py` | `verify_rekberpay_signature(secret, header, raw_body)` for your webhook receiver, plus a self-check |
| `rekberpay_client.py` | The small API client both flows use: bearer key, a fresh `Idempotency-Key` per write, retries with the same key, multipart, dry-run |

## Run

```bash
python3 verify_webhook.py          # self-check, no network
python3 platform_flow.py --dry-run # print every request, send nothing
python3 b2b_flow.py --dry-run

export REKBERPAY_API_KEY=rpe_test_xxx   # your Sandbox key
python3 platform_flow.py
python3 platform_flow.py --confirm      # release with your own confirm (needs orders:confirm)
python3 b2b_flow.py
```

| Variable | Default |
|----------|---------|
| `REKBERPAY_API_KEY` | none. Without it the scripts run in dry-run mode |
| `REKBERPAY_API_BASE` | `https://api.rekberpay.com/v1` |

The flows refuse anything but a `rpe_test_` key, because they use Sandbox shortcuts. The Platform key needs `read`, `write`, `users`, `kyc`, `orders`, `balance:read` and `withdraw`. The B2B key needs `read` and `write`. A key acts with its creator's current workspace role: funding, approving and releasing need `finance` or higher. Only an admin or owner can create keys.

## Use the verifier

Pass the raw body bytes, not parsed JSON. With Flask:

```python
import json
import os

from flask import Flask, request

from verify_webhook import verify_rekberpay_signature

app = Flask(__name__)


@app.post("/rekberpay/webhooks")
def rekberpay_webhook():
    raw = request.get_data()  # read the bytes before anything parses them
    if not verify_rekberpay_signature(os.environ["REKBERPAY_WEBHOOK_SECRET"], request.headers.get("X-RekberPay-Signature"), raw):
        return "bad signature", 400
    event = json.loads(raw)
    # Store event["id"] once (deduplicate), answer fast, work in the background.
    return "", 204
```

See the [main README](../../README.md) for the API rules.
