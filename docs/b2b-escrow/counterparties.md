# Counterparties and payout accounts

Base path: `https://api.rekberpay.com/v1/enterprise`. Auth, scopes, idempotency and errors are in the [main README](../../README.md). A key acts with its creator's role; the role named below is the lowest that may call. Writes need `write` on the key.

Errors every route here can answer: `400 INVALID_MODE` (an `X-Enterprise-Mode` header that is not `sandbox` or `live`), `401 INVALID_TOKEN`, `401 KEY_IP_NOT_ALLOWED`, `403 KEY_IN_BROWSER`, `403 KEY_MODE_MISMATCH`, `403 LIVE_LOCKED`, `403 NO_WORKSPACE` (an `X-Enterprise-Account` header or `account_id` query naming another workspace), `403 SUSPENDED` (the key creator's account is suspended), `429 RATE_LIMITED`; on writes also `403 FORBIDDEN` (role too low), `403 SCOPE_REQUIRED` (read-only key) and `409 CONCURRENT_MODIFICATION` (two writes raced; nothing changed, send it again).

A **counterparty** is the company you trade with. A **payout instruction** is a bank account that receives released money. In Live a payout instruction starts `pending_review` and RekberPay verifies it before it can receive money; a live release also needs the counterparty's business verification (`kyb_status: "verified"`). In Sandbox an instruction is `verified` at once and only ever receives test payouts.

## List counterparties

`GET /v1/enterprise/counterparties`

- **Role:** any member

| Query | Description |
|-------|-------------|
| `q` | Name contains (the first 100 characters are used) |
| `kyb_status` | `not_started`, `pending`, `verified`, `rejected` or `suspended` |
| `page`, `limit` | Default 1 and 20. `limit` 1 to 50 |

```bash
curl "https://api.rekberpay.com/v1/enterprise/counterparties?kyb_status=verified&limit=20" \
  -H "Authorization: Bearer rpe_test_xxx"
```

`200 OK` (trimmed)

```json
{
    "success": true,
    "data": [
        {
            "id": "bbbbbbb3-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
            "name": "Straits Packaging Co",
            "country_code": "SG",
            "contact_email": "grace@straitspackaging.test",
            "contact_name": "Grace Lim",
            "relationship": "vendor",
            "kyb_status": "not_started",
            "created_at": "2026-09-30T07:03:06.162Z",
            "workspace": null,
            "link_pending": true,
            "unlinked_from": null,
            "payout_override_until": null
        }
    ],
    "pagination": { "page": 1, "limit": 20, "total": 1, "total_pages": 1 }
}
```

`workspace` is the counterparty's own RekberPay workspace (`{ "id", "name" }`) when it is linked, else `null`. `link_pending` is `true` while a link request waits for an answer. `unlinked_from` names the workspace it was unlinked from, until a new link is accepted. `payout_override_until` is a date only when RekberPay lets Live payouts to this counterparty through while its verification is still open, else `null`.

## Add a counterparty

`POST /v1/enterprise/counterparties`

The call checks the company name first (ignoring case, punctuation and forms like `PT`, `CV`, `Tbk`). If one matches, it answers `409 DUPLICATE_COUNTERPARTY` and adds nothing.

- **Role:** `operator`
- **Idempotency:** honoured

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `name` | string | Yes | 2 to 180 characters |
| `relationship` | string | Yes | `buyer`, `seller`, `both`, `vendor` or `client` |
| `country_code` | string | Yes | Two letters, for example `ID` |
| `contact_name` | string | No | 1 to 120 characters |
| `contact_email` | string | No | A valid email, at most 254 characters |
| `allow_duplicate` | boolean | No | `true` adds it even though the name matches an existing one |

```bash
curl -X POST "https://api.rekberpay.com/v1/enterprise/counterparties" \
  -H "Authorization: Bearer rpe_test_xxx" \
  -H "Idempotency-Key: 2f8a6c1e-5b3d-4e7f-9a0b-1c2d3e4f5a6b" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "PT Contoh Pemasok",
    "country_code": "ID",
    "relationship": "vendor",
    "contact_email": "billing@pemasok.example"
  }'
```

`201 Created`

```json
{
    "success": true,
    "data": {
        "id": "65a9cb75-cdda-42b1-ba52-92556224d81a",
        "name": "PT Contoh Pemasok",
        "country_code": "ID",
        "contact_email": "billing@pemasok.example",
        "contact_name": null,
        "relationship": "vendor",
        "kyb_status": "not_started"
    }
}
```

`409 Conflict` when the name matches:

```json
{
    "success": false,
    "error": {
        "code": "DUPLICATE_COUNTERPARTY",
        "message": "You already have a counterparty named PT Contoh Pemasok. Use it, or add this one anyway.",
        "existing": [
            {
                "id": "65a9cb75-cdda-42b1-ba52-92556224d81a",
                "name": "PT Contoh Pemasok",
                "country_code": "ID",
                "kyb_status": "not_started",
                "linked": false
            }
        ]
    }
}
```

| Status | Code | Cause |
|--------|------|-------|
| `400` | `INVALID_BODY` | A field failed validation |
| `409` | `DUPLICATE_COUNTERPARTY` | Use `error.existing[0].id`, or send `allow_duplicate: true` |

## Update a counterparty

`PATCH /v1/enterprise/counterparties/:id`

Any field from Add except `allow_duplicate`, at least one. If a verified counterparty changes `name` or `country_code`, its `kyb_status` goes back to `not_started` and the answer says `kyb_reset: true`.

- **Role:** `operator`
- **Idempotency:** not supported. A retry runs the call again.

```bash
curl -X PATCH "https://api.rekberpay.com/v1/enterprise/counterparties/65a9cb75-cdda-42b1-ba52-92556224d81a" \
  -H "Authorization: Bearer rpe_test_xxx" \
  -H "Content-Type: application/json" \
  -d '{ "contact_name": "Rina Wijaya" }'
```

`200 OK`: the counterparty fields (`id`, `name`, `country_code`, `contact_email`, `contact_name`, `relationship`, `kyb_status`, `created_at`) plus `kyb_reset`.

| Status | Code | Cause |
|--------|------|-------|
| `400` | `INVALID_BODY` | A field failed validation, or the body was empty |
| `404` | `NOT_FOUND` | No counterparty with this ID |
| `409` | `COUNTERPARTY_HAS_LIVE_DEALS`, `COUNTERPARTY_LIVE_VERIFIED` | A Sandbox key tried to change the name or country that Live relies on |

## List payout instructions

`GET /v1/enterprise/payout-instructions`

- **Role:** any member

| Query | Description |
|-------|-------------|
| `counterparty_id` | Only this counterparty |
| `status` | `draft`, `pending_review`, `verified` or `suspended` |
| `page`, `limit` | Default 1 and 20. `limit` 1 to 50 |

```bash
curl "https://api.rekberpay.com/v1/enterprise/payout-instructions?counterparty_id=65a9cb75-cdda-42b1-ba52-92556224d81a&status=verified" \
  -H "Authorization: Bearer rpe_test_xxx"
```

`200 OK`: a list of payout instructions, shaped as below, with `pagination`.

## Get a payout instruction

`GET /v1/enterprise/payout-instructions/:id`

- **Role:** any member

```bash
curl "https://api.rekberpay.com/v1/enterprise/payout-instructions/07fe6fe5-8633-4713-af38-63e30ff1405a" \
  -H "Authorization: Bearer rpe_test_xxx"
```

`200 OK`: one payout instruction, shaped as below. `404 NOT_FOUND` when it is not in your workspace and mode.

## Add a payout instruction

`POST /v1/enterprise/payout-instructions`

`account_holder` must be the verified name of the company it pays: the counterparty's, or your own workspace's for a workspace-wide instruction (leave `counterparty_id` out). Account numbers are never returned in full: `account_number_masked` shows the first 4 and last 2 characters (`****` for 6 characters or fewer).

- **Role:** `finance`
- **Idempotency:** honoured
- **Rate limit:** 30 a minute

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `label` | string | Yes | 2 to 120 characters |
| `counterparty_id` | UUID or null | No | The counterparty it pays. Leave out for workspace-wide |
| `currency` | string | Yes | `IDR`, `USD`, `SGD`, `MYR` or `EUR` |
| `bank_name` | string | Yes | 2 to 100 characters |
| `account_number` | string | Yes | 6 to 80 letters or digits. Spaces and dashes are dropped |
| `account_holder` | string | Yes | 2 to 160 characters |
| `country_code` | string | Yes | Two letters |

```bash
curl -X POST "https://api.rekberpay.com/v1/enterprise/payout-instructions" \
  -H "Authorization: Bearer rpe_test_xxx" \
  -H "Idempotency-Key: 7a1b2c3d-4e5f-4061-8a7b-9c0d1e2f3a4b" \
  -H "Content-Type: application/json" \
  -d '{
    "label": "Pemasok main account",
    "counterparty_id": "65a9cb75-cdda-42b1-ba52-92556224d81a",
    "currency": "IDR",
    "bank_name": "Bank Contoh",
    "account_number": "1234567890",
    "account_holder": "PT Contoh Pemasok",
    "country_code": "ID"
  }'
```

`201 Created` (Sandbox)

```json
{
    "success": true,
    "data": {
        "id": "07fe6fe5-8633-4713-af38-63e30ff1405a",
        "label": "Pemasok main account",
        "counterparty": {
            "id": "65a9cb75-cdda-42b1-ba52-92556224d81a",
            "name": "PT Contoh Pemasok"
        },
        "currency": "IDR",
        "bank_name": "Bank Contoh",
        "account_number_masked": "1234****90",
        "account_holder": "PT Contoh Pemasok",
        "country_code": "ID",
        "status": "verified",
        "signed": true,
        "verified_at": "2026-10-28T14:33:09.063Z",
        "created_at": "2026-10-28T14:33:09.064Z",
        "updated_at": "2026-10-28T14:33:09.064Z"
    }
}
```

In Live the same call answers `"status": "pending_review"` and `"verified_at": null`.

| Status | Code | Cause |
|--------|------|-------|
| `400` | `INVALID_BODY` | A field failed validation |
| `404` | `COUNTERPARTY_NOT_FOUND` | The counterparty is not in this workspace |
| `422` | `BANK_NAME_MISMATCH` | `account_holder` is not the verified name of the company it pays. Nothing is stored |
| `503` | `SIGNING_NOT_CONFIGURED` | Payout signing is not available right now. Retry later |

You get `payout_instruction.created`, and `payout_instruction.verified` once RekberPay verifies it.

Updating and deleting payout instructions, counterparty verification links and linked workspaces are in the full reference: [Payout instructions](https://docs.rekberpay.com/reference/enterprise-approvals#add-a-payout-instruction), [Counterparties](https://docs.rekberpay.com/reference/enterprise-workspace#list-counterparties).
