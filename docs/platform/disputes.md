# Platform disputes

Base path: `https://api.rekberpay.com/v1/enterprise/platform`. Every write needs `write` on the key and an `Idempotency-Key`. The errors every Platform route can answer are listed in [settings.md](settings.md).

A dispute stops a paid order. Every timer pauses and a pending confirm is cancelled. The money stays with the payment partner. RekberPay's mediation team decides, unless RekberPay switched on `partner_resolves_disputes` for your workspace (see [Decide a dispute](#decide-a-dispute-when-rekberpay-allows-it)). RekberPay then forwards the matching release or refund instruction. Guide: [Disputes on marketplace orders](https://docs.rekberpay.com/guides/platform-disputes).

| `outcome` in `dispute.resolved` | Milestone | Money |
|----------------------------------|-----------|-------|
| `release` | `released` | The seller's partner balance gets `payout_amount` |
| `refund` | `refunded` | The buyer's partner balance gets `amount` plus `buyer_fee`. The payment method fee is not refunded |
| `split` | `released` (with `refund_amount` set) | The buyer gets `refund_amount` plus the same share of `buyer_fee`, the seller the rest minus the same share of `seller_fee`, rounded down |
| `resume` | `shipped` | Nothing moves. The automatic release restarts with the time that was left |

Refunds go to the buyer's partner balance with you, not to their card or bank. You can pay it out with a [withdrawal](balances-and-withdrawals.md).

## Open a dispute

`POST /v1/enterprise/platform/deals/:id/milestones/:mid/dispute`

For the buyer or the seller, on a `paid`, `shipped`, `received` or `release_pending` milestone. The answer is the milestone.

- **Scope:** `orders`
- **Rate limit:** 60 a minute per key

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `reason` | string | Yes | 10 to 700 characters, without `<`, `>` or `"` |
| `raised_by` | string | Yes | `buyer` or `seller` |

```bash
curl -X POST "https://api.rekberpay.com/v1/enterprise/platform/deals/3e4f5a6b-7c8d-4e9f-a0b1-c2d3e4f5a6b7/milestones/4f5a6b7c-8d9e-4fa0-b1c2-d3e4f5a6b7c8/dispute" \
  -H "Authorization: Bearer rpe_test_xxx" \
  -H "Idempotency-Key: b5c6d7e8-f90a-4516-8728-93a4b5c6d7e8" \
  -H "Content-Type: application/json" \
  -d '{
    "reason": "The desk arrived with a cracked top. Photos are in the chat.",
    "raised_by": "buyer"
  }'
```

`200 OK` (trimmed)

```json
{
    "success": true,
    "data": {
        "id": "4f5a6b7c-8d9e-4fa0-b1c2-d3e4f5a6b7c8",
        "sequence": 1,
        "title": "Deposit",
        "status": "disputed",
        "amount": 1000000,
        "funding_amount": 1010000,
        "payout_amount": 990000,
        "refund_amount": null,
        "courier": "JNE",
        "tracking_number": "JNE0012345678",
        "shipped_at": "2026-10-21T09:00:00.000Z"
    }
}
```

| Status | Code | Cause |
|--------|------|-------|
| `400` | `INVALID_BODY` | `reason` or `raised_by` is missing or not valid |
| `404` | `NOT_FOUND` | No such order or milestone |
| `409` | `INVALID_STATE` | The milestone cannot be disputed in its current status |

You get `dispute.opened`, and later `dispute.resolved`.

## Add dispute evidence

`POST /v1/enterprise/platform/deals/:id/milestones/:mid/dispute/evidence` as `multipart/form-data`

Adds a statement and files to an open dispute. Only RekberPay's mediation team sees them. The `Idempotency-Key` is bound to the path, not the files: use a new key for new evidence.

- **Scope:** `orders`
- **Rate limit:** 60 a minute per key

| Part | Type | Required | Description |
|------|------|----------|-------------|
| `note` | text | Yes | One part, 3 to 700 characters (at most 4,096 bytes), without `<`, `>` or `"` |
| `files` | file | Yes | 1 to 5 parts with this name. JPG, PNG, WebP or PDF, up to 10 MB each. At most 50 files per dispute |

```bash
curl -X POST "https://api.rekberpay.com/v1/enterprise/platform/deals/3e4f5a6b-7c8d-4e9f-a0b1-c2d3e4f5a6b7/milestones/4f5a6b7c-8d9e-4fa0-b1c2-d3e4f5a6b7c8/dispute/evidence" \
  -H "Authorization: Bearer rpe_test_xxx" \
  -H "Idempotency-Key: c6d7e8f9-0a1b-4627-9839-a4b5c6d7e8f9" \
  -F "note=Photos of the cracked top and the courier receipt." \
  -F "files=@desk-top.jpg" \
  -F "files=@courier-receipt.pdf"
```

`201 Created`

```json
{
    "success": true,
    "data": {
        "milestone_id": "4f5a6b7c-8d9e-4fa0-b1c2-d3e4f5a6b7c8",
        "status": "disputed",
        "files_added": 2
    }
}
```

| Status | Code | Cause |
|--------|------|-------|
| `400` | `INVALID_BODY` | Not multipart, no file, a part with another name, or the note is not valid |
| `400` | `TYPE_NOT_ALLOWED`, `TYPE_MISMATCH`, `IMAGE_DECODE_FAILED`, `IMAGE_TOO_LARGE`, `FILE_EMPTY`, `POLYGLOT` | A file was refused |
| `400` | `PDF_ENCRYPTED` and the other `PDF_*` codes | A PDF is locked, damaged or holds active content |
| `404` | `NOT_FOUND` | No such order or milestone |
| `409` | `NOT_DISPUTED` | The dispute is not open |
| `409` | `EVIDENCE_LIMIT_REACHED` | The dispute already holds 50 files |
| `413` | `FILE_TOO_LARGE` | A file is over 10 MB |
| `429` | `QUOTA_EXCEEDED` | The daily upload limit of the key's creator is reached |
| `500`, `503` | `STORAGE_FAILED` | Nothing was added. Retry with a new `Idempotency-Key` |
| `503` | `PDF_CHECK_UNAVAILABLE` | PDFs cannot be checked right now. Retry later or send photos |

You get `dispute.evidence_added`.

## Decide a dispute (when RekberPay allows it)

`POST /v1/enterprise/platform/deals/:id/milestones/:mid/dispute/resolve`

Off by default. Only works while `partner_resolves_disputes` is `true` in [`GET /settings`](settings.md); otherwise it answers `403 PARTNER_DISPUTE_DISABLED`. The outcomes and the money are the same as in the table above.

- **Scope:** `orders:confirm`
- **Rate limit:** 30 a minute per key

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `outcome` | string | Yes | `release`, `refund`, `split` or `resume` |
| `refund_amount` | integer | With `split` only | Whole rupiah from 1 to the milestone `amount` minus 1: what goes back to the buyer |
| `note` | string | Yes | 5 to 700 characters, kept with the decision |

| Status | Code | Cause |
|--------|------|-------|
| `400` | `INVALID_BODY` | A field is missing or not valid, or `refund_amount` sent without `split` |
| `400` | `INVALID_REFUND_AMOUNT` | `refund_amount` is out of range |
| `403` | `PARTNER_DISPUTE_DISABLED` | RekberPay has not switched this on for your workspace |
| `404` | `NOT_FOUND` | No such order or milestone |
| `409` | `NOT_DISPUTED` | The milestone is not disputed |
| `409` | `INVALID_STATE` | `resume` on a milestone that was never shipped |
| `409` | `PROPOSAL_STALE` | The milestone was resumed and disputed again since you read it |
| `409` | `ALREADY_SETTLED` | The money of this milestone was already settled |

`200 OK` with the result, including `milestone_id`, `status`, `outcome` and `deal_status`. You get `dispute.resolved`. Reference: [Decide a dispute](https://docs.rekberpay.com/reference/enterprise-platform#decide-a-dispute).
