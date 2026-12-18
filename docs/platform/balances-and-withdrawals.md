# Platform balances and withdrawals

Base path: `https://api.rekberpay.com/v1/enterprise/platform`. Every write needs `write` on the key and an `Idempotency-Key`. The errors every Platform route can answer are listed in [settings.md](settings.md).

A release adds the seller's `payout_amount` to their **partner balance**: money from your orders only. A refund adds to the buyer's partner balance. You pay a user out to a bank account you added for them. The money is held by the payment partner; RekberPay forwards the payout instruction. The key's creator must be `finance` or higher for every call on this page.

Guide: [Balances and withdrawals](https://docs.rekberpay.com/guides/platform-balances-and-withdrawals).

## Read a balance

`GET /v1/enterprise/platform/users/:ref/balance`

- **Scope:** `balance:read`
- **Rate limit:** 120 a minute per key

```bash
curl "https://api.rekberpay.com/v1/enterprise/platform/users/seller-2001/balance" \
  -H "Authorization: Bearer rpe_test_xxx"
```

`200 OK`

```json
{
    "success": true,
    "data": {
        "partner_balance": 990000
    }
}
```

`main_balance`, the person's own RekberPay balance, is added only when they let you manage their whole balance (`balance_scope: "full_balance"`), and never for a Sandbox key.

| Status | Code | Cause |
|--------|------|-------|
| `404` | `NOT_FOUND` | No active link with this ref |

## List bank accounts

`GET /v1/enterprise/platform/users/:ref/bank-accounts`

- **Scope:** `withdraw`
- **Rate limit:** 120 a minute per key

```bash
curl "https://api.rekberpay.com/v1/enterprise/platform/users/seller-2001/bank-accounts" \
  -H "Authorization: Bearer rpe_test_xxx"
```

`200 OK`

```json
{
    "success": true,
    "data": [
        {
            "id": "5a6b7c8d-9e0f-4a1b-8c2d-3e4f5a6b7c8d",
            "bank_code": "BCA",
            "account_number_masked": "•••• 7890",
            "holder_name": "Budi Santoso",
            "usable_after": "2026-10-22T08:00:00.000Z",
            "usable": false,
            "is_test": true,
            "created_at": "2026-10-21T08:00:00.000Z"
        }
    ]
}
```

## Add a bank account

`POST /v1/enterprise/platform/users/:ref/bank-accounts`

The holder name must match the user's name on RekberPay (the KTP name once KYC is approved). The account can receive withdrawals only after a cooling-off of 24 hours by default, so add it early. A saved account cannot be edited.

- **Scope:** `withdraw`
- **Rate limit:** 30 a minute per key

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `bank_code` | string | Yes | 2 to 40 letters, digits or `_`, for example `BCA`. Sets the withdrawal fee rail (see below) |
| `account_number` | string | Yes | 5 to 30 digits, without spaces |
| `holder_name` | string | Yes | 1 to 120 characters, without `<`, `>` or `"` |

```bash
curl -X POST "https://api.rekberpay.com/v1/enterprise/platform/users/seller-2001/bank-accounts" \
  -H "Authorization: Bearer rpe_test_xxx" \
  -H "Idempotency-Key: e8f90a1b-2c3d-4849-ba5b-c6d7e8f90a1b" \
  -H "Content-Type: application/json" \
  -d '{
    "bank_code": "BCA",
    "account_number": "1234567890",
    "holder_name": "Budi Santoso"
  }'
```

`201 Created`

```json
{
    "success": true,
    "data": {
        "id": "5a6b7c8d-9e0f-4a1b-8c2d-3e4f5a6b7c8d",
        "bank_code": "BCA",
        "account_number_masked": "•••• 7890",
        "holder_name": "Budi Santoso",
        "usable_after": "2026-10-22T07:58:00.000Z",
        "usable": false,
        "is_test": true,
        "created_at": "2026-10-21T07:58:00.000Z"
    }
}
```

| Status | Code | Cause |
|--------|------|-------|
| `400` | `INVALID_BODY` | A field is missing or not valid |
| `404` | `NOT_FOUND` | No active link with this ref |
| `409` | `BANK_ACCOUNT_EXISTS` | This bank and number are already saved. Carries `bank_account_id` |
| `409` | `BANK_ACCOUNT_LIMIT` | The user already has 10 payout bank accounts with you |
| `422` | `NAME_MISMATCH` | The holder name does not match. Nothing is stored |

You get `bank_account.added`.

## Skip the cooling-off (Sandbox)

`POST /v1/enterprise/platform/users/:ref/bank-accounts/:id/simulate/skip-cooling-off`

Makes a Sandbox bank account usable now. Answers `404` in Live. Send an empty body. The answer is the bank account with `"usable": true`.

- **Scope:** `withdraw`
- **Rate limit:** 30 a minute per key

```bash
curl -X POST "https://api.rekberpay.com/v1/enterprise/platform/users/seller-2001/bank-accounts/5a6b7c8d-9e0f-4a1b-8c2d-3e4f5a6b7c8d/simulate/skip-cooling-off" \
  -H "Authorization: Bearer rpe_test_xxx" \
  -H "Idempotency-Key: f90a1b2c-3d4e-495a-8b6c-d7e8f90a1b2c" \
  -H "Content-Type: application/json" \
  -d '{}'
```

| Status | Code | Cause |
|--------|------|-------|
| `400` | `INVALID_BODY` | The body is not empty |
| `404` | `NOT_FOUND` | A Live request, or no active link with this ref |
| `404` | `BANK_ACCOUNT_NOT_FOUND` | The account is not this user's with you |

## Request a withdrawal

`POST /v1/enterprise/platform/users/:ref/withdrawals`

Pays out part or all of the balance to a saved bank account past its cooling-off. The user's KYC must be verified. A large Live withdrawal starts `pending_review` and waits for RekberPay. A Sandbox withdrawal completes at once as test data.

- **Scope:** `withdraw`
- **Rate limit:** 30 a minute per key

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `amount` | integer | Yes | Whole rupiah, the fee included |
| `bank_account_id` | UUID | Yes | A saved bank account of this user |
| `from` | string | No | `partner` (default) or `main`. `main` needs `full_balance` consent and never works in Sandbox |

```bash
curl -X POST "https://api.rekberpay.com/v1/enterprise/platform/users/seller-2001/withdrawals" \
  -H "Authorization: Bearer rpe_test_xxx" \
  -H "Idempotency-Key: 9b4d6f81-3a05-4c27-8e19-d1f3a5c7e9b2" \
  -H "Content-Type: application/json" \
  -d '{
    "amount": 990000,
    "bank_account_id": "5a6b7c8d-9e0f-4a1b-8c2d-3e4f5a6b7c8d"
  }'
```

`201 Created`

```json
{
    "success": true,
    "data": {
        "id": "6b7c8d9e-0f1a-4b2c-9d3e-4f5a6b7c8d9e",
        "partner_user_ref": "seller-2001",
        "status": "completed",
        "from": "partner",
        "amount": 990000,
        "fee": 4000,
        "fee_rail": "bifast",
        "net_amount": 986000,
        "bank_account_id": "5a6b7c8d-9e0f-4a1b-8c2d-3e4f5a6b7c8d",
        "is_test": true,
        "created_at": "2026-10-21T09:45:00.000Z",
        "updated_at": "2026-10-21T09:45:00.000Z",
        "processed_at": "2026-10-21T09:45:00.000Z"
    }
}
```

`status` is `pending`, `pending_review`, `processing`, `completed`, `rejected` or `returned`. You get `withdrawal.requested`, then `withdrawal.settled` or `withdrawal.failed` (the money is back in the balance). A paid withdrawal the bank sends back becomes `returned` (`withdrawal.returned`).

**Fees.** One fee per withdrawal, taken out of `amount`; the bank receives `net_amount`.

| `fee_rail` | When | Default fee |
|------------|------|-------------|
| `bifast` | `bank_code` is an accepted BI-FAST code, such as `BCA`, `BRI`, `BNI`, `MANDIRI`, `BSI` | Rp4.000 |
| `online_transfer` | Any other bank code | Rp8.000 |
| `null` | An e-wallet code: `GOPAY`, `OVO`, `DANA`, `SHOPEEPAY`, `LINKAJA` | Set by RekberPay |

The full list of accepted codes is in [Accepted bank codes](https://docs.rekberpay.com/reference/enterprise-platform#accepted-bank-codes). The minimum is Rp10.000 by default; read `limits` on an `INVALID_AMOUNT` answer instead of hard-coding it.

| Status | Code | Cause |
|--------|------|-------|
| `400` | `INVALID_BODY` | A field is missing or not valid |
| `403` | `KYC_REQUIRED` | The user's KYC is not verified (in Sandbox, the simulated KYC). Nothing moves |
| `403` | `RISK_BLOCKED` | RekberPay screening refused it |
| `404` | `NOT_FOUND` | No active link with this ref, or `main` without consent |
| `404` | `BANK_ACCOUNT_NOT_FOUND` | No such bank account for this user |
| `409` | `BANK_ACCOUNT_COOLING_OFF` | Still in cooling-off. Carries `usable_after` |
| `409` | `ACCOUNT_NOT_ACTIVE` | The account is closing |
| `409` | `TRY_AGAIN` | Another change to this user was saved at the same moment. Retry the same request |
| `422` | `INVALID_AMOUNT` | Outside the limits. Carries `limits` (`min_idr`, `max_idr`, `step_idr`) |
| `422` | `INSUFFICIENT_BALANCE` | The balance is too low |
| `422` | `FEE_EXCEEDS_AMOUNT` | The fee is not lower than the amount |
| `422` | `NAME_MISMATCH` | The bank account holder no longer matches the user's name |
| `422` | `SANDBOX_MAIN_BALANCE` | A Sandbox withdrawal asked for `main` |
| `500` | `WITHDRAWAL_FAILED` | Could not be saved. Nothing was charged. Retry |
| `503` | `BLOCKLIST_UNAVAILABLE` | Screening is briefly unavailable. Retry with the same `Idempotency-Key` |

## Get a withdrawal

`GET /v1/enterprise/platform/users/:ref/withdrawals/:id`

- **Scope:** `withdraw`
- **Rate limit:** 120 a minute per key

```bash
curl "https://api.rekberpay.com/v1/enterprise/platform/users/seller-2001/withdrawals/6b7c8d9e-0f1a-4b2c-9d3e-4f5a6b7c8d9e" \
  -H "Authorization: Bearer rpe_test_xxx"
```

`200 OK`: the same shape as the request answer.

| Status | Code | Cause |
|--------|------|-------|
| `404` | `NOT_FOUND` | No such withdrawal for this user |
