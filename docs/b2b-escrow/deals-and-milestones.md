# B2B deals and milestones

Base path: `https://api.rekberpay.com/v1/enterprise`. Auth, scopes, idempotency and errors are in the [main README](../../README.md). The common errors are listed at the top of [counterparties.md](counterparties.md).

A deal has 1 to 20 milestones of Rp10.000 to Rp50.000.000.000 each. It starts as a `draft`, which you can still edit. Activating freezes the terms and the fee, then the deal waits for funding.

**Deal statuses:** `draft`, `terms_review`, `awaiting_funding`, `funded`, `in_progress`, `disputed`, `completed`, `cancelled`.

**Funding mode.** Choose it explicitly.

| `funding_mode` | How the payer pays |
|----------------|--------------------|
| `upfront` | One payment for the whole deal, due 7 days after activation. Every milestone is funded at once |
| `per_milestone` | Each milestone is paid on its own |

When you leave it out, a deal created with a workspace key is `per_milestone` (a dashboard deal is `upfront`).

**Fee.** Each deal carries a platform fee. The default is 2% of the deal total with a Rp5.000 minimum (the minimum applies to IDR deals only), paid in full by your workspace. RekberPay can set other terms for your workspace, including volume tiers, so never hard-code the rate: the `fee` block on the deal is the real number, and it is frozen once the deal is activated. `fee_allocation` says who pays it: `buyer` (your workspace), `seller` (the counterparty) or `split`. See [Enterprise platform fee](https://docs.rekberpay.com/reference/enterprise-fees).

Guides: [Enterprise quickstart](https://docs.rekberpay.com/guides/enterprise-quickstart), [Milestone deal](https://docs.rekberpay.com/guides/enterprise-milestone-deal).

## List deals

`GET /v1/enterprise/deals`

B2B deals your workspace owns, in the key's mode, newest first. Platform orders never show here.

- **Role:** any member

| Query | Description |
|-------|-------------|
| `status` | A deal status. An unknown value is ignored, not refused |
| `q` | Title or reference contains, up to 100 characters |
| `page`, `limit` | Default 1 and 20. `limit` 1 to 50 |

```bash
curl "https://api.rekberpay.com/v1/enterprise/deals?status=in_progress&limit=20" \
  -H "Authorization: Bearer rpe_test_xxx"
```

`200 OK` (trimmed)

```json
{
    "success": true,
    "data": [
        {
            "id": "00fd2881-a2e2-4def-8d22-c7b2470b7a89",
            "reference": "DEAL-2026-0003",
            "title": "Packaging line retrofit",
            "status": "in_progress",
            "currency": "IDR",
            "total_amount": 25000000,
            "funded_amount": 25000000,
            "released_amount": 10000000,
            "platform_fee": 500000,
            "cross_border": false,
            "is_test": true,
            "counterparty_name": "PT Contoh Pemasok",
            "milestone_count": 2,
            "released_count": 1,
            "refund_pending": false,
            "created_at": "2026-10-28T14:33:09.100Z",
            "updated_at": "2026-10-28T14:33:09.432Z"
        }
    ],
    "pagination": { "page": 1, "limit": 20, "total": 1, "total_pages": 1 }
}
```

## Get a deal

`GET /v1/enterprise/deals/:id`

The deal, its milestones with their payouts, its events and an outcome summary.

- **Role:** any member

```bash
curl "https://api.rekberpay.com/v1/enterprise/deals/00fd2881-a2e2-4def-8d22-c7b2470b7a89" \
  -H "Authorization: Bearer rpe_test_xxx"
```

`200 OK` (cut to the totals and one milestone)

```json
{
    "success": true,
    "data": {
        "deal": {
            "status": "in_progress",
            "funded_amount": 25000000,
            "released_amount": 10000000
        },
        "milestones": [
            {
                "id": "51191549-0ebf-4426-8a01-7e5dd8cf6f3c",
                "status": "released",
                "disbursements": [
                    {
                        "id": "5baab054-8c33-4ffe-bd5a-b88081ee605a",
                        "amount": 10000000,
                        "status": "settled",
                        "instruction_label": "Pemasok main account",
                        "settled_at": "2026-10-28T14:33:09.432Z"
                    }
                ]
            }
        ]
    }
}
```

`404 NOT_FOUND` when the deal is not in your workspace and mode.

## Create a deal

`POST /v1/enterprise/deals`

- **Role:** `operator`
- **Idempotency:** honoured

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `title` | string | Yes | 2 to 180 characters, without `<`, `>` or `"` |
| `milestones` | array | Yes | 1 to 20 items, see below |
| `counterparty_id` | UUID or null | No | Needed before activation |
| `description` | string | No | At most 1,000 characters |
| `external_ref` | string | No | Your own reference, for example a PO number. At most 80 characters |
| `currency` | string | No | `IDR` (default), `USD`, `SGD`, `MYR` or `EUR` |
| `cross_border` | boolean | No | Default `false` |
| `funding_mode` | string | No | `upfront` or `per_milestone` |
| `fee_allocation` | string | No | `buyer`, `seller` or `split`. Default: the workspace default |
| `fee_buyer_percent` | integer | No | 0 to 100, your share of the fee. Required with `split`. With `buyer` it may only be `100`, with `seller` only `0` |

Each milestone:

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `title` | string | Yes | 2 to 180 characters, without `<`, `>` or `"` |
| `amount` | integer | Yes | 10,000 to 50,000,000,000 |
| `required_evidence` | string | No | What the supplier must show, at most 300 characters |
| `due_at` | string | No | ISO 8601 date-time with offset |

```bash
curl -X POST "https://api.rekberpay.com/v1/enterprise/deals" \
  -H "Authorization: Bearer rpe_test_xxx" \
  -H "Idempotency-Key: 3b4c5d6e-7f80-4192-a3b4-c5d6e7f80912" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Packaging line retrofit",
    "external_ref": "PO-1793197989105",
    "counterparty_id": "65a9cb75-cdda-42b1-ba52-92556224d81a",
    "currency": "IDR",
    "funding_mode": "upfront",
    "milestones": [
      { "title": "Design sign-off", "amount": 10000000 },
      { "title": "Installation", "amount": 15000000 }
    ]
  }'
```

`201 Created` (trimmed)

```json
{
    "success": true,
    "data": {
        "deal": {
            "id": "00fd2881-a2e2-4def-8d22-c7b2470b7a89",
            "reference": "DEAL-2026-0003",
            "title": "Packaging line retrofit",
            "external_ref": "PO-1793197989105",
            "status": "draft",
            "currency": "IDR",
            "total_amount": 25000000,
            "funded_amount": 0,
            "released_amount": 0,
            "is_test": true,
            "fee": {
                "rate_percent": 2,
                "min_fee": 5000,
                "platform_fee": 500000,
                "allocation": "buyer",
                "buyer_fee": 500000,
                "seller_fee": 0,
                "funding_total": 25500000,
                "payout_total": 25000000,
                "frozen": false
            },
            "counterparty": {
                "id": "65a9cb75-cdda-42b1-ba52-92556224d81a",
                "name": "PT Contoh Pemasok",
                "country_code": "ID",
                "kyb_status": "not_started",
                "relationship": "vendor",
                "workspace": null
            },
            "payout_kyb": { "ok": true, "reason": "test_deal" },
            "funding_mode": "upfront",
            "funding_due_at": null,
            "fund_whole_deal": null
        },
        "milestones": [
            {
                "id": "51191549-0ebf-4426-8a01-7e5dd8cf6f3c",
                "title": "Design sign-off",
                "amount": 10000000,
                "buyer_fee": 200000,
                "funding_amount": 10200000,
                "payout_amount": 10000000,
                "status": "draft",
                "approvals_required": 1
            },
            {
                "id": "787bb8a0-1ac4-4328-9d05-de9e3c772532",
                "title": "Installation",
                "amount": 15000000,
                "buyer_fee": 300000,
                "funding_amount": 15300000,
                "payout_amount": 15000000,
                "status": "draft",
                "approvals_required": 1
            }
        ]
    }
}
```

`approvals_required` is 2 for a milestone at or above the workspace's four-eyes threshold (Rp100.000.000 by default).

| Status | Code | Cause |
|--------|------|-------|
| `400` | `INVALID_BODY` | A field failed validation. `error.details.fieldErrors` names it |
| `400` | `INVALID_FEE_ALLOCATION` | `split` without `fee_buyer_percent`, or a percent that disagrees with `buyer` or `seller` |
| `404` | `COUNTERPARTY_NOT_FOUND` | The counterparty is not in this workspace |
| `409` | `COUNTERPARTY_UNLINKED` | The counterparty was unlinked from its workspace |
| `409` | `COUNTERPARTY_LIVE_LOCKED` | Live only: the linked workspace's Live is still locked |
| `409` | `DEAL_CREATE_BUSY` | Another deal is being created at the same moment. Try again |
| `409` | `CONCURRENT_MODIFICATION` | Two writes raced. Nothing changed. Send it again |

You get `deal.created`.

## Add a milestone

`POST /v1/enterprise/deals/:id/milestones`

Adds one milestone to a draft deal. The body is one milestone (fields as above). Answers `201` with the full deal.

- **Role:** `operator`
- **Idempotency:** honoured

```bash
curl -X POST "https://api.rekberpay.com/v1/enterprise/deals/00fd2881-a2e2-4def-8d22-c7b2470b7a89/milestones" \
  -H "Authorization: Bearer rpe_test_xxx" \
  -H "Idempotency-Key: 4c5d6e7f-8091-4a2b-b4c5-d6e7f8091a2b" \
  -H "Content-Type: application/json" \
  -d '{ "title": "Training", "amount": 5000000 }'
```

| Status | Code | Cause |
|--------|------|-------|
| `400` | `INVALID_BODY` | A field failed validation |
| `404` | `NOT_FOUND` | No such deal |
| `409` | `NOT_DRAFT` | Only draft deals can be edited |
| `409` | `TOO_MANY_MILESTONES` | The deal already has 20 milestones |

## Activate a deal

`POST /v1/enterprise/deals/:id/activate`

Moves a draft and its milestones to `awaiting_funding`. The fee freezes (`fee.frozen: true`). Send `{}`.

- **Role:** `operator`
- **Idempotency:** honoured

```bash
curl -X POST "https://api.rekberpay.com/v1/enterprise/deals/00fd2881-a2e2-4def-8d22-c7b2470b7a89/activate" \
  -H "Authorization: Bearer rpe_test_xxx" \
  -H "Idempotency-Key: 5d6e7f80-91a2-4b3c-85d6-e7f8091a2b3c" \
  -H "Content-Type: application/json" \
  -d '{}'
```

`200 OK`: the full deal. The fields that change on an upfront deal:

```json
{
    "success": true,
    "data": {
        "deal": {
            "status": "awaiting_funding",
            "funding_due_at": "2026-11-04T14:33:09.206Z",
            "fund_whole_deal": { "amount": 25500000, "currency": "IDR" }
        }
    }
}
```

| Status | Code | Cause |
|--------|------|-------|
| `404` | `NOT_FOUND` | No such deal |
| `409` | `NOT_DRAFT` | The deal is not a draft |
| `409` | `COUNTERPARTY_REQUIRED` | Set a counterparty first |
| `409` | `NO_MILESTONES` | Add at least one milestone first |
| `409` | `FEE_NOT_AGREED` | A linked counterparty workspace has not agreed the fee split |
| `409` | `COUNTERPARTY_LIVE_LOCKED` | Live only: the linked workspace's Live is still locked |

You get `deal.activated`.

## Cancel a deal

`POST /v1/enterprise/deals/:id/cancel`

With nothing funded the deal is cancelled at once. With money held, your workspace cancels alone when the counterparty has no linked workspace (`200` with `refunds`), and proposes a cancellation by agreement when it has one (`202`). A refund instruction is forwarded for each funded milestone. Send `{}`.

- **Role:** `operator`; `finance` when the deal holds money
- **Idempotency:** honoured
- **Rate limit:** 30 a minute

```bash
curl -X POST "https://api.rekberpay.com/v1/enterprise/deals/00fd2881-a2e2-4def-8d22-c7b2470b7a89/cancel" \
  -H "Authorization: Bearer rpe_test_xxx" \
  -H "Idempotency-Key: 6e7f8091-a2b3-4c4d-96e7-f8091a2b3c4d" \
  -H "Content-Type: application/json" \
  -d '{}'
```

| Status | Code | Cause |
|--------|------|-------|
| `403` | `FORBIDDEN` | The deal holds money and the role is below `finance` |
| `404` | `NOT_FOUND` | No such deal |
| `409` | `INVALID_STATE` | Already cancelled |
| `409` | `NOT_CANCELLABLE` | Nothing is left to cancel: only disputed or released milestones remain. A disputed milestone stays with its dispute |
| `409` | `CANCEL_ALREADY_PROPOSED` | A proposal already waits for the counterparty |
| `409` | `PAYMENT_IN_PROGRESS` | A live payment can still land. Wait for it to be confirmed or expire |

Answers:

- `200 OK` with the full deal when it was cancelled. When money was held, the answer also has `refunds`, a list of `{ "milestone_id", "amount" }`.
- `202 Accepted` with `{ "status": "cancel_proposed", "expires_at": "..." }` when the counterparty's workspace must confirm. Nothing is cancelled until it does.

You get `deal.cancelled`, and `refund.*` events for funded milestones.

Editing a draft (`PATCH /deals/:id`, `PATCH /deals/:id/milestones/:mid`), shared deals and fee agreements are in the [Enterprise deals reference](https://docs.rekberpay.com/reference/enterprise-deals).
