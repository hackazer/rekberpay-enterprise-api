# B2B funding, approvals and release

Base path: `https://api.rekberpay.com/v1/enterprise`. Auth, scopes, idempotency and errors are in the [main README](../../README.md). The common errors are listed at the top of [counterparties.md](counterparties.md).

The flow per milestone: **fund**, **deliver** (submit evidence), **approve**, **release**. The money is held by the payment partner from funding until release; RekberPay forwards the release instruction, and each payout goes to a verified payout instruction.

**Milestone statuses** you will meet: `draft`, `awaiting_funding`, `funded`, `evidence_submitted`, `revision_requested`, `approved`, `released`, `disputed`, `cancelled`.

**Four-eyes.** A milestone at or above the four-eyes threshold needs two different approvers. In Live the person (or key creator) who delivered a milestone can never decide on it (`409 SUBMITTER_CANNOT_APPROVE`), so decide with a key made by another member with the `finance` role or higher, or in the dashboard. In Sandbox one key may deliver and approve its own test deal.

Guides: [Approve, release and settle](https://docs.rekberpay.com/guides/approve-release-and-settle), [Split payouts](https://docs.rekberpay.com/guides/split-payouts).

## Fund the whole deal (Sandbox)

`POST /v1/enterprise/deals/:id/fund`

Funds an active `upfront` deal with test money. Every milestone becomes `funded`.

- **Role:** `finance`
- **Idempotency:** honoured
- **Rate limit:** 30 a minute

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `reference` | string | No | Your test reference, 1 to 120 characters. No other field is allowed |

```bash
curl -X POST "https://api.rekberpay.com/v1/enterprise/deals/00fd2881-a2e2-4def-8d22-c7b2470b7a89/fund" \
  -H "Authorization: Bearer rpe_test_xxx" \
  -H "Idempotency-Key: 7f8091a2-b3c4-4d5e-a7f8-091a2b3c4d5e" \
  -H "Content-Type: application/json" \
  -d '{ "reference": "TEST-001" }'
```

`200 OK`

```json
{
    "success": true,
    "data": {
        "milestone_ids": [
            "51191549-0ebf-4426-8a01-7e5dd8cf6f3c",
            "787bb8a0-1ac4-4328-9d05-de9e3c772532"
        ],
        "funded_amount": 25500000,
        "deal_status": "funded"
    }
}
```

`funded_amount` here is what the payer paid, fee included.

| Status | Code | Cause |
|--------|------|-------|
| `400` | `INVALID_BODY` | A field other than `reference`, or `reference` too long |
| `404` | `NOT_FOUND` | No such deal |
| `409` | `LIVE_FUNDING_IS_PLATFORM_CONFIRMED` | A Live key. In Live the payer pays real money and RekberPay confirms it |
| `409` | `NOT_UPFRONT` | The deal is paid per milestone |
| `409` | `DEAL_NOT_ACTIVE` | The deal is still a draft |
| `409` | `FEE_NOT_AGREED` | The fee split is not agreed with the linked workspace yet |
| `409` | `CONCURRENT_MODIFICATION` | Already funded, or changed while the call ran |

You get `milestone.funded` for each milestone and `deal.funded`.

## Fund one milestone (Sandbox)

`POST /v1/enterprise/deals/:id/milestones/:mid/fund`

Funds one milestone of an active `per_milestone` deal with test money. On an `upfront` deal it funds a milestone added after the whole deal was funded.

- **Role:** `finance`
- **Idempotency:** honoured
- **Rate limit:** 30 a minute

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `method` | string | Yes | `qris`, `va`, `ewallet`, `wire` or `sandbox`. Send `sandbox`. Whatever you send, it is recorded as test money |
| `reference` | string | No | Your test reference, 1 to 120 characters |

```bash
curl -X POST "https://api.rekberpay.com/v1/enterprise/deals/00fd2881-a2e2-4def-8d22-c7b2470b7a89/milestones/51191549-0ebf-4426-8a01-7e5dd8cf6f3c/fund" \
  -H "Authorization: Bearer rpe_test_xxx" \
  -H "Idempotency-Key: 8091a2b3-c4d5-4e6f-b809-1a2b3c4d5e6f" \
  -H "Content-Type: application/json" \
  -d '{ "method": "sandbox", "reference": "TEST-001" }'
```

`200 OK`

```json
{
    "success": true,
    "data": {
        "milestone": {
            "id": "51191549-0ebf-4426-8a01-7e5dd8cf6f3c",
            "deal_id": "00fd2881-a2e2-4def-8d22-c7b2470b7a89",
            "status": "funded",
            "amount": 10000000,
            "buyer_fee": 200000,
            "funding_amount": 10200000,
            "funding_method": "sandbox"
        },
        "deal_status": "in_progress"
    }
}
```

| Status | Code | Cause |
|--------|------|-------|
| `400` | `INVALID_BODY` | `method` missing or not valid |
| `404` | `NOT_FOUND` | No such milestone |
| `409` | `LIVE_FUNDING_IS_PLATFORM_CONFIRMED` | A Live key. Checked before anything else |
| `409` | `FUND_WHOLE_DEAL` | An upfront deal not funded yet: fund the whole deal |
| `409` | `DEAL_NOT_ACTIVE` | The deal is still a draft |
| `409` | `FEE_NOT_AGREED` | The fee split is not agreed with the linked workspace yet |
| `409` | `LIVE_DEAL_IN_SANDBOX` | A live deal cannot take Sandbox test money |
| `409` | `CONCURRENT_MODIFICATION` | The milestone is not `awaiting_funding` |

**Live funding** is a real payment (`POST /deals/:id/milestones/:mid/pay` or `POST /deals/:id/pay`). See [Fund a live milestone](https://docs.rekberpay.com/guides/fund-a-live-milestone).

## Deliver a milestone

`POST /v1/enterprise/deals/:id/milestones/:mid/submit-evidence`

Says what was delivered and opens the approval round. Works on a `funded` or `revision_requested` milestone.

- **Role:** `operator`
- **Idempotency:** honoured
- **Rate limit:** 30 a minute

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `evidence_summary` | string | Yes | 10 to 500 characters |
| `document_ids` | UUID[] | No | Up to 10 documents of this workspace, deal or milestone |

```bash
curl -X POST "https://api.rekberpay.com/v1/enterprise/deals/00fd2881-a2e2-4def-8d22-c7b2470b7a89/milestones/51191549-0ebf-4426-8a01-7e5dd8cf6f3c/submit-evidence" \
  -H "Authorization: Bearer rpe_test_xxx" \
  -H "Idempotency-Key: 91a2b3c4-d5e6-4f70-8912-a3b4c5d6e7f8" \
  -H "Content-Type: application/json" \
  -d '{ "evidence_summary": "Design drawings signed by both sides on site." }'
```

`200 OK`

```json
{
    "success": true,
    "data": {
        "milestone_id": "51191549-0ebf-4426-8a01-7e5dd8cf6f3c",
        "status": "evidence_submitted",
        "approvals_required": 1,
        "deal_status": "funded"
    }
}
```

| Status | Code | Cause |
|--------|------|-------|
| `400` | `INVALID_BODY` | Summary too short or too long |
| `400` | `INVALID_DOCUMENTS` | A document is not in this workspace, deal or milestone, or (from Sandbox, while Live is in use) it is a workspace document not yet on a deal |
| `404` | `NOT_FOUND` | No such milestone |
| `409` | `INVALID_STATE` | The milestone is not `funded` or `revision_requested` |
| `409` | `PAYEE_DELIVERS` | The deal is shared with the counterparty's workspace, which delivers itself |

You get `milestone.evidence_submitted` and `approval.requested`.

## List the approval queue

`GET /v1/enterprise/approvals`

Milestones waiting for a decision (`evidence_submitted`), oldest delivery first, in the key's mode.

- **Role:** any member

| Query | Description |
|-------|-------------|
| `status` | Leave out for the open queue. `decided` for milestones delivered in the last 30 days that are now `approved`, `released` or `revision_requested`, newest first. `ready` for approved milestones not yet released, oldest approval first |
| `page`, `limit` | Default 1 and 20. `limit` 1 to 50 |

```bash
curl "https://api.rekberpay.com/v1/enterprise/approvals?status=ready" \
  -H "Authorization: Bearer rpe_test_xxx"
```

`200 OK` (one item)

```json
{
    "success": true,
    "data": [
        {
            "milestone_id": "aaaaaaa5-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            "deal_id": "bbbbbbb5-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
            "deal_reference": "DEAL-2026-0003",
            "deal_title": "Electronic control boards, lot 7",
            "milestone_title": "Goods in transit",
            "status": "evidence_submitted",
            "amount": 150000000,
            "currency": "IDR",
            "counterparty_name": "Harbourline Components Pte Ltd",
            "risk_tier": "standard",
            "evidence_summary": "Bill of lading HLCU-5521 and the export declaration for all 600 boards.",
            "evidence_submitted_at": "2026-10-13T09:33:06.162Z",
            "due_at": "2026-10-15T14:33:06.162Z",
            "approvals_required": 2,
            "approvals_done": 1,
            "my_decision": "approved",
            "submitted_by": { "id": "88888884-8888-4888-8888-888888888888", "name": "Sari Wibowo" }
        }
    ],
    "pagination": { "page": 1, "limit": 20, "total": 1, "total_pages": 1 }
}
```

## Get an approval

`GET /v1/enterprise/approvals/:milestoneId`

One milestone's review: the delivery, the history, the decision state and `proposed`, the payout a release would make. Read `proposed.payout_amount` before you release.

- **Role:** any member

```bash
curl "https://api.rekberpay.com/v1/enterprise/approvals/51191549-0ebf-4426-8a01-7e5dd8cf6f3c" \
  -H "Authorization: Bearer rpe_test_xxx"
```

`200 OK` (cut to `proposed`; the answer also has `item`, `how_we_got_here`, `impact`, `decision` and `evidence`)

```json
{
    "success": true,
    "data": {
        "proposed": {
            "amount": 10000000,
            "seller_fee": 0,
            "payout_amount": 10000000,
            "currency": "IDR",
            "destination": {
                "label": "Pemasok main account",
                "bank_name": "Bank Contoh",
                "account_number_masked": "1234****90"
            },
            "deal_progress_pct": 0,
            "payout_kyb": { "ok": true, "reason": "test_deal", "kyb_status": null }
        }
    }
}
```

## Decide on a delivery

`POST /v1/enterprise/approvals/:milestoneId/decide`

Approves, rejects or asks for a revision. With four-eyes the first approval leaves the milestone `evidence_submitted` with `approvals_done: 1`; the second makes it `approved`. A rejection or a revision request moves it to `revision_requested`. An approval cannot be undone.

- **Role:** `finance`
- **Idempotency:** honoured
- **Rate limit:** 30 a minute

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `decision` | string | Yes | `approved`, `rejected` or `revision_requested` |
| `note` | string | With `rejected` or `revision_requested` | 5 to 700 characters |

```bash
curl -X POST "https://api.rekberpay.com/v1/enterprise/approvals/51191549-0ebf-4426-8a01-7e5dd8cf6f3c/decide" \
  -H "Authorization: Bearer rpe_test_xxx" \
  -H "Idempotency-Key: a2b3c4d5-e6f7-4081-9a2b-3c4d5e6f7081" \
  -H "Content-Type: application/json" \
  -d '{ "decision": "approved" }'
```

`200 OK`

```json
{
    "success": true,
    "data": {
        "milestone_id": "51191549-0ebf-4426-8a01-7e5dd8cf6f3c",
        "approval_id": "40d96f6a-bd79-4590-82b8-39383026a2ce",
        "decision": "approved",
        "milestone_status": "approved",
        "approvals_required": 1,
        "approvals_done": 1
    }
}
```

| Status | Code | Cause |
|--------|------|-------|
| `400` | `INVALID_BODY` | Decision not valid, or a note is missing |
| `404` | `NOT_FOUND` | No such milestone |
| `409` | `NOT_AWAITING_APPROVAL` | The milestone is not `evidence_submitted` |
| `409` | `ALREADY_DECIDED` | This person already decided in this round |
| `409` | `SUBMITTER_CANNOT_APPROVE` | Live only: the deliverer cannot decide |
| `409` | `NO_PENDING_APPROVAL` | Every approval in this round is taken |

You get `approval.decided`, and `milestone.approved` or `milestone.revision_requested`.

## Release a milestone

`POST /v1/enterprise/deals/:id/milestones/:mid/release`

Releases an `approved` milestone to one to five verified payout instructions. The split amounts must add up exactly to the milestone `payout_amount` (the amount minus the counterparty's fee share). Release is final. In Sandbox the payout settles at once as test money. In Live each split becomes a `queued` disbursement. RekberPay forwards it as a payout instruction to the payment partner, and it moves to `processing`, then `settled` or `failed`.

If the counterparty workspace chose its own payout account on this deal (`deal.payee_payout_chosen: true`), send `{}` with no splits.

- **Role:** `finance`
- **Idempotency:** honoured
- **Rate limit:** 30 a minute

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `splits` | array | Yes, unless the counterparty chose its payout account | 1 to 5 items |
| `splits[].payout_instruction_id` | UUID | Yes | A verified instruction in the deal currency, for this counterparty or workspace-wide. Each at most once |
| `splits[].amount` | integer | Yes | Whole rupiah, more than 0 |

```bash
curl -X POST "https://api.rekberpay.com/v1/enterprise/deals/00fd2881-a2e2-4def-8d22-c7b2470b7a89/milestones/51191549-0ebf-4426-8a01-7e5dd8cf6f3c/release" \
  -H "Authorization: Bearer rpe_test_xxx" \
  -H "Idempotency-Key: b3c4d5e6-f708-4192-ab3c-4d5e6f708192" \
  -H "Content-Type: application/json" \
  -d '{
    "splits": [
      { "payout_instruction_id": "07fe6fe5-8633-4713-af38-63e30ff1405a", "amount": 10000000 }
    ]
  }'
```

`200 OK`

```json
{
    "success": true,
    "data": {
        "milestone_id": "51191549-0ebf-4426-8a01-7e5dd8cf6f3c",
        "status": "released",
        "deal_status": "in_progress",
        "seller_fee": 0,
        "payout_amount": 10000000,
        "disbursements": [
            {
                "id": "5baab054-8c33-4ffe-bd5a-b88081ee605a",
                "payout_instruction_id": "07fe6fe5-8633-4713-af38-63e30ff1405a",
                "amount": 10000000,
                "currency": "IDR",
                "status": "settled",
                "is_test": true
            }
        ]
    }
}
```

| Status | Code | Cause |
|--------|------|-------|
| `400` | `INVALID_BODY` | Splits missing, empty, more than 5, or one instruction used twice |
| `400` | `SPLITS_MISMATCH` | The splits do not add up to `payout_amount`. Nothing is released |
| `400` | `INSTRUCTION_NOT_ELIGIBLE` | An instruction is not verified, not in the deal currency, or for another counterparty |
| `404` | `NOT_FOUND` | No such deal or milestone |
| `409` | `NOT_APPROVED` | Only an approved milestone can be released |
| `409` | `PAYEE_CHOSE_PAYOUT` | The counterparty chose its account. Release without splits |
| `409` | `COUNTERPARTY_KYB_REQUIRED` | Live: the counterparty is not verified, so the money stays held. Carries `counterparty_id`, `kyb_status`, `verify_path` |
| `409` | `TEST_DEAL`, `LIVE_DEAL_IN_SANDBOX` | Sandbox and Live mixed up. Sandbox never affects Live |
| `409` | `PAYOUT_INSTRUCTION_TAMPERED` | An instruction failed its integrity check. Contact RekberPay |
| `422` | `BANK_NAME_MISMATCH` | An instruction's holder is not the payee's verified name. Nothing is released |
| `503` | `SIGNING_NOT_CONFIGURED` | Payout signing is not available right now |

You get `milestone.released` and `disbursement.*` events. When every milestone is done, the deal is `completed`.

## Dispute a milestone

`POST /v1/enterprise/deals/:id/milestones/:mid/dispute`

Freezes a `funded`, `evidence_submitted` or `approved` milestone. The money stays held. RekberPay reviews it and resolves it to funded (work continues), released, or cancelled (your workspace is refunded the milestone amount plus the fee share it funded). On a workspace deal only RekberPay resolves a dispute.

- **Role:** `operator`
- **Idempotency:** honoured
- **Rate limit:** 30 a minute

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `reason` | string | Yes | 10 to 700 characters |
| `document_ids` | UUID[] | No | Up to 10 documents of your workspace to file with the dispute |

```bash
curl -X POST "https://api.rekberpay.com/v1/enterprise/deals/00fd2881-a2e2-4def-8d22-c7b2470b7a89/milestones/787bb8a0-1ac4-4328-9d05-de9e3c772532/dispute" \
  -H "Authorization: Bearer rpe_test_xxx" \
  -H "Idempotency-Key: c4d5e6f7-0819-4a2b-bc4d-5e6f70819a2b" \
  -H "Content-Type: application/json" \
  -d '{ "reason": "The installation was not finished on the agreed date." }'
```

`200 OK`

```json
{
    "success": true,
    "data": {
        "milestone_id": "787bb8a0-1ac4-4328-9d05-de9e3c772532",
        "status": "disputed",
        "deal_status": "disputed"
    }
}
```

| Status | Code | Cause |
|--------|------|-------|
| `400` | `INVALID_BODY` | Reason too short or too long |
| `400` | `INVALID_DOCUMENTS` | A document is not in your workspace or belongs elsewhere |
| `404` | `NOT_FOUND` | No such milestone |
| `409` | `INVALID_STATE` | The milestone cannot be disputed now |

You get `dispute.opened`, later `dispute.resolved`.

## List payouts

`GET /v1/enterprise/payouts`

Payouts (disbursements) across all B2B deals in the key's mode, newest first, with a `summary`: `today_count`, `today_amount`, `avg_settlement_minutes` (last 30 days, or `null`) and `queued_amount`. The list also has `pagination`.

- **Role:** any member

| Query | Description |
|-------|-------------|
| `status` | `queued`, `processing`, `settled` or `failed` |
| `page`, `limit` | Default 1 and 20. `limit` 1 to 50 |

```bash
curl "https://api.rekberpay.com/v1/enterprise/payouts?status=settled" \
  -H "Authorization: Bearer rpe_test_xxx"
```

`200 OK` (one item, `summary` left out)

```json
{
    "success": true,
    "data": {
        "items": [
            {
                "id": "44444446-4444-4444-8444-444444444444",
                "deal_id": "eeeeeee4-eeee-4eee-8eee-eeeeeeeeeeee",
                "deal_reference": "DEAL-2026-0009",
                "milestone_id": "fffffff4-ffff-4fff-8fff-ffffffffffff",
                "milestone_title": "Tooling and proof approval",
                "payout_instruction_id": "fffffff3-ffff-4fff-8fff-ffffffffffff",
                "instruction_label": "Harbourline IDR collection account",
                "bank_name": "Bank Contoh",
                "account_number_masked": "3320****43",
                "amount": 25000000,
                "currency": "IDR",
                "status": "queued",
                "failure_reason": null,
                "settled_at": null,
                "created_at": "2026-10-13T14:33:16.480Z",
                "updated_at": "2026-10-13T14:33:16.480Z"
            }
        ]
    }
}
```

A failed payout stays `failed` with a `failure_reason` until RekberPay queues it again. The milestone stays `released`.
