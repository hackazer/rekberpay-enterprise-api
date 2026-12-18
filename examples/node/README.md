# Node.js examples

Node.js 18 or later. No dependencies: only built-in `fetch`, `FormData` and `node:crypto`.

| File | What it does |
|------|--------------|
| `platform-flow.js` | One Platform API order in Sandbox: create a seller and a buyer, verify the seller (Sandbox KYC), add a bank account, create the order, get the checkout link, pay it with test money, ship, release, read the balance, withdraw |
| `b2b-flow.js` | One B2B escrow milestone in Sandbox: counterparty, payout account, deal, activate, fund with test money, deliver, approve, release |
| `verify-webhook.js` | `verifyRekberPaySignature(secret, header, rawBody)` for your webhook receiver, plus a self-check |
| `lib.js` | The small API client both flows use: bearer key, a fresh `Idempotency-Key` per write, retries with the same key, dry-run |

## Run

```bash
node verify-webhook.js          # self-check, no network
node platform-flow.js --dry-run # print every request, send nothing
node b2b-flow.js --dry-run

export REKBERPAY_API_KEY=rpe_test_xxx   # your Sandbox key
node platform-flow.js
node platform-flow.js --confirm         # release with your own confirm (needs orders:confirm)
node b2b-flow.js
```

| Variable | Default |
|----------|---------|
| `REKBERPAY_API_KEY` | none. Without it the scripts run in dry-run mode |
| `REKBERPAY_API_BASE` | `https://api.rekberpay.com/v1` |

The flows refuse anything but a `rpe_test_` key, because they use Sandbox shortcuts. The Platform key needs `read`, `write`, `users`, `kyc`, `orders`, `balance:read` and `withdraw`. The B2B key needs `read` and `write`. A key acts with its creator's current workspace role: funding, approving and releasing need `finance` or higher. Only an admin or owner can create keys.

## Use the verifier

Pass the raw body, not parsed JSON. With Express:

```js
import express from 'express';
import { verifyRekberPaySignature } from './verify-webhook.js';

const app = express();
app.post('/rekberpay/webhooks', express.raw({ type: 'application/json' }), (req, res) => {
    if (!verifyRekberPaySignature(process.env.REKBERPAY_WEBHOOK_SECRET, req.get('X-RekberPay-Signature'), req.body)) {
        return res.status(400).send('bad signature');
    }
    const event = JSON.parse(req.body.toString('utf8'));
    // Store event.id once (deduplicate), answer fast, work in the background.
    res.status(204).end();
});
```

See the [main README](../../README.md) for the API rules.
