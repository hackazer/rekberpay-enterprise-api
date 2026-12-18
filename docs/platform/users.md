# Platform users

Base path: `https://api.rekberpay.com/v1/enterprise/platform`. Every write needs `write` on the key and an `Idempotency-Key` (UUID v4). The errors every Platform route can answer are listed in [settings.md](settings.md). Every route here needs the `users` scope. Writes share a budget of 30 a minute per key, reads 120 a minute per key. Bodies are strict: an unknown field answers `400 INVALID_BODY`.

You name every person with your own `partner_user_ref`: 1 to 128 letters, digits or `_ . : @ + = -`. RekberPay never returns its own user ids. A new email gets a RekberPay account at once, unclaimed and without a password, linked to you. An email that already has an account gets a request to link, which the person confirms by email (`pending_consent`). While a link is `pending_consent` or `revoked`, every call about that ref answers `404` except [Get a user](#get-a-user) and [Create or link a user](#create-or-link-a-user).

Guide: [Create and link users](https://docs.rekberpay.com/guides/platform-create-and-link-users).

## Create or link a user

`POST /v1/enterprise/platform/users`

- **Scope:** `users`
- **Rate limit:** 30 a minute per key

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `partner_user_ref` | string | Yes | Your id for this person |
| `email` | string | Yes | One address, at most 254 characters, stored in lowercase. In Sandbox it must be on `example.com` (or a subdomain), `example.test`, or a `.test` or `.example` domain |
| `full_name` | string | Yes | 1 to 120 characters, without `<`, `>` or `"`. Ignored for a known email |
| `phone` | string or null | No | 6 to 32 digits, spaces, `+`, `-`, dots or brackets |

```bash
curl -X POST "https://api.rekberpay.com/v1/enterprise/platform/users" \
  -H "Authorization: Bearer rpe_test_xxx" \
  -H "Idempotency-Key: 6f1d2c3b-4a5e-4f60-8a7b-1c2d3e4f5a60" \
  -H "Content-Type: application/json" \
  -d '{
    "partner_user_ref": "seller-2001",
    "email": "budi.seller@example.com",
    "full_name": "Budi Santoso",
    "phone": "+6281234567890"
  }'
```

`201 Created`

```json
{
    "success": true,
    "data": {
        "id": "7c1e2d3f-4a5b-4c6d-8e7f-901a2b3c4d5e",
        "partner_user_ref": "seller-2001",
        "link_status": "active",
        "origin": "created",
        "claimed": false,
        "kyc_status": "none",
        "balance_scope": "partner_funds",
        "limits": {
            "capped": true,
            "kyc_status": "none",
            "per_escrow_max": 10000000,
            "daily_max": 25,
            "lifetime_max": 10000000,
            "max_order_now": 10000000
        },
        "email_masked": "b***@example.com"
    }
}
```

| Case | Status | `link_status` |
|------|--------|---------------|
| New email | `201` | `active` |
| Known email, or a revoked link reopened | `201` | `pending_consent` (Sandbox adds `connect_url`, a 24 hour link, instead of an email) |
| Same ref and email again | `200` | unchanged. For a link still `pending_consent`, Live re-sends the email at most once per 10 minutes |

| Field | Meaning |
|-------|---------|
| `id` | The link id |
| `origin` | `created` (you made the account) or `linked` (the person had one) |
| `claimed` | `true` once the person controls the account. `null` unless the link is active |
| `kyc_status` | `none`, `pending`, `verified` or `rejected` |
| `balance_scope` | `partner_funds`, or `full_balance` when the person let you manage their whole balance |
| `limits` | Non-KYC limits: rupiah per order, orders per 24 hours, lifetime rupiah, and `max_order_now`. RekberPay can change them, so read them here. `{ "capped": false, "kyc_status": "verified" }` once verified |

| Status | Code | Cause |
|--------|------|-------|
| `400` | `INVALID_BODY` | A field is missing or not valid |
| `409` | `REF_IN_USE` | This ref is linked to a different email |
| `409` | `USER_ALREADY_LINKED` | This person is already linked to you under another ref |
| `422` | `USER_NOT_AVAILABLE` | RekberPay cannot add this person, or a Sandbox key sent the email of an account not made in Sandbox. Nothing is stored |
| `422` | `SANDBOX_EMAIL_REQUIRED` | A Sandbox key sent an email outside the test domains |
| `429` | `MAIL_LIMIT_REACHED` | Live only: too many confirmation emails today for this link or address. Wait `Retry-After` |
| `429` | `USER_DECLINED_RECENTLY` | Live only: the person declined or ended the link less than 7 days ago. Wait `Retry-After` |

Both `429` answers carry a `Retry-After` header and `error.retry_after_seconds`.

You get `platform.user.linked` when the link becomes active.

## Get a user

`GET /v1/enterprise/platform/users/:ref`

Reads one link in any status. Personal fields are filled only while the link is `active`.

- **Scope:** `users`

```bash
curl "https://api.rekberpay.com/v1/enterprise/platform/users/seller-2001" \
  -H "Authorization: Bearer rpe_test_xxx"
```

`200 OK`: the same shape as the create answer.

| Status | Code | Cause |
|--------|------|-------|
| `404` | `NOT_FOUND` | No link with this ref in your workspace |

## Update a user

`PATCH /v1/enterprise/platform/users/:ref`

Changes the name, phone or email of an account you created that nobody claimed yet. Name and phone change at once. An email change sends a 24 hour confirmation link to the new address (Sandbox returns `email_change_url` instead).

- **Scope:** `users`

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `full_name` | string | No | 1 to 120 characters. Refused once the name is locked |
| `phone` | string or null | No | As on create. `null` removes it |
| `email` | string | No | The new address. Same rules as on create |

Send at least one field.

```bash
curl -X PATCH "https://api.rekberpay.com/v1/enterprise/platform/users/seller-2001" \
  -H "Authorization: Bearer rpe_test_xxx" \
  -H "Idempotency-Key: 0a1b2c3d-4e5f-4a6b-8c7d-8e9f0a1b2c3d" \
  -H "Content-Type: application/json" \
  -d '{ "phone": "+6281299998888" }'
```

`200 OK`: the user, plus `"email_change": "verification_sent"` when you sent an email. The answer is the same when the new address already belongs to another account; then no email goes out.

| Status | Code | Cause |
|--------|------|-------|
| `400` | `INVALID_BODY` | No field sent, or a field is not valid |
| `404` | `NOT_FOUND` | No active link with this ref |
| `409` | `USER_MANAGED_BY_OWNER` | The person claimed the account, or it was theirs before they linked |
| `409` | `NAME_LOCKED` | KYC approved, or a balance, a payout bank account or a paid order exists |
| `422` | `SANDBOX_EMAIL_REQUIRED` | A Sandbox key sent an email outside the test domains |
| `429` | `MAIL_LIMIT_REACHED` | Live only: too many email changes or confirmations today |

## Unlink a user

`DELETE /v1/enterprise/platform/users/:ref`

Revokes the link. The account and its money stay with the person. To link again, create the user again with the same email; the person must confirm.

- **Scope:** `users`

```bash
curl -X DELETE "https://api.rekberpay.com/v1/enterprise/platform/users/seller-2001" \
  -H "Authorization: Bearer rpe_test_xxx" \
  -H "Idempotency-Key: 1b2c3d4e-5f60-4b7c-8d8e-9f0a1b2c3d4e"
```

`200 OK`

```json
{
    "success": true,
    "data": {
        "id": "7c1e2d3f-4a5b-4c6d-8e7f-901a2b3c4d5e",
        "partner_user_ref": "seller-2001",
        "link_status": "revoked",
        "origin": "created",
        "claimed": null,
        "kyc_status": null,
        "balance_scope": "partner_funds",
        "limits": null,
        "email_masked": null
    }
}
```

| Status | Code | Cause |
|--------|------|-------|
| `404` | `NOT_FOUND` | No active link with this ref |

You get `platform.user.unlinked`.

## Create a claim link

`POST /v1/enterprise/platform/users/:ref/claim-link`

Lets the person take over an account you created. They still need the 6 digit code RekberPay emails to the address on file.

- **Scope:** `users`

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `delivery` | string | Yes | `email`: RekberPay emails a 24 hour link (`202`, no link in the answer). At most one email per 2 minutes and 10 a day per account; past that the answer is the same but no email goes out. `link`: you get a single use 30 minute link (`200`) |

```bash
curl -X POST "https://api.rekberpay.com/v1/enterprise/platform/users/seller-2001/claim-link" \
  -H "Authorization: Bearer rpe_test_xxx" \
  -H "Idempotency-Key: 2c3d4e5f-6071-4c8d-9e9f-0a1b2c3d4e5f" \
  -H "Content-Type: application/json" \
  -d '{ "delivery": "link" }'
```

`200 OK`

```json
{
    "success": true,
    "data": {
        "url": "https://rekberpay.com/claim/<claim-token>",
        "expires_at": "2026-10-21T08:30:00.000Z"
    }
}
```

With `delivery: "email"` the answer is `202` with `{ "delivery": "email" }`. In Sandbox no email is sent and the `202` adds `claim_url` (a 30 minute link) and `expires_at`.

| Status | Code | Cause |
|--------|------|-------|
| `400` | `INVALID_BODY` | `delivery` is missing or not `email` or `link` |
| `404` | `NOT_FOUND` | No active link with this ref |
| `409` | `USER_MANAGED_BY_OWNER` | The account is already claimed, or was the person's own |

You get `platform.user.claimed` once the person claims it.

## Not covered here

Account deletion (`POST`, `GET`, `DELETE /users/:ref/deletion` and the Sandbox `.../deletion/simulate/complete`) and reputation (`GET /users/:ref/reputation`) are in the [Platform API reference](https://docs.rekberpay.com/reference/enterprise-platform#request-account-deletion).
