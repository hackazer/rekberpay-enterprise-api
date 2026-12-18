# Platform shipping and release

Base path: `https://api.rekberpay.com/v1/enterprise/platform`. Every write needs `write` on the key and an `Idempotency-Key`. The errors every Platform route can answer are listed in [settings.md](settings.md).

After the buyer pays, you report the shipment. The money goes to the seller's partner balance in one of these ways:

- the buyer confirms receipt on RekberPay (`milestone.received`, then `milestone.released`),
- you confirm for the buyer with the `orders:confirm` scope (`milestone.release_pending` and `milestone.released`),
- nobody acts and the automatic release runs out (`milestone.auto_released`).

The payment partner holds the money until then. RekberPay forwards the release instruction.

| Timer | Starts | Default | When it runs out |
|-------|--------|---------|------------------|
| Automatic release | `shipped_at` | 72 hours with a tracking number, 36 without | Released to the seller (`received_by: "auto"`) |
| Your confirm wait | Your confirm | `confirm_delay_minutes`, 0 by default (release at once). RekberPay can set 10 minutes up to 72 hours | Released to the seller (`received_by: "partner"`) |
| No-ship refund | `paid_at` | Off until RekberPay switches it on | A `paid` milestone never shipped is refunded to the buyer's partner balance (`milestone.auto_refunded`) |

A timer lands within about 5 minutes after it is due. Guide: [Shipping, confirm and auto release](https://docs.rekberpay.com/guides/platform-shipping-confirm-auto-release).

## Ship a milestone

`POST /v1/enterprise/platform/deals/:id/milestones/:mid/ship`

Reports the shipment for the seller: `paid` to `shipped`. Starts the automatic release clock. The answer is the milestone.

- **Scope:** `orders`
- **Rate limit:** 60 a minute per key

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `courier` | string | Yes | 1 to 60 characters |
| `tracking_number` | string or null | No | 1 to 80 characters |
| `proof_attachment_ids` | string[] | No | Up to 5 seller attachment ids of this deal, posted as one seller chat message |

These three are the only fields. Any other field answers `400 INVALID_BODY`.

```bash
curl -X POST "https://api.rekberpay.com/v1/enterprise/platform/deals/3e4f5a6b-7c8d-4e9f-a0b1-c2d3e4f5a6b7/milestones/4f5a6b7c-8d9e-4fa0-b1c2-d3e4f5a6b7c8/ship" \
  -H "Authorization: Bearer rpe_test_xxx" \
  -H "Idempotency-Key: 8293a4b5-c6d7-42e3-94f5-60718293a4b5" \
  -H "Content-Type: application/json" \
  -d '{ "courier": "JNE", "tracking_number": "JNE0012345678" }'
```

`200 OK` (fee fields trimmed)

```json
{
    "success": true,
    "data": {
        "id": "4f5a6b7c-8d9e-4fa0-b1c2-d3e4f5a6b7c8",
        "sequence": 1,
        "title": "Deposit",
        "status": "shipped",
        "amount": 1000000,
        "funding_amount": 1010000,
        "payout_amount": 990000,
        "paid_at": "2026-10-21T08:12:40.000Z",
        "courier": "JNE",
        "tracking_number": "JNE0012345678",
        "shipped_at": "2026-10-21T09:00:00.000Z",
        "received_at": null,
        "received_by": null,
        "auto_release_at": "2026-10-24T09:00:00.000Z",
        "release_at": null,
        "released_at": null,
        "extend_count": 0,
        "disputed_at": null
    }
}
```

| Status | Code | Cause |
|--------|------|-------|
| `400` | `INVALID_BODY` | `courier` or `tracking_number` missing or too long, or more than 5 proof ids |
| `404` | `NOT_FOUND` | No such order or milestone |
| `409` | `INVALID_STATE` | Only a `paid` milestone can be shipped |
| `409` | `AWB_IN_USE` | The same courier and tracking number is on another order of different people |
| `409` | `AWB_PREDATES_PAYMENT` | The courier recorded this number before the milestone was paid |
| `422` | `ATTACHMENT_INVALID` | A proof id is not a seller file of this deal, or is already used. Nothing was shipped |
| `429` | `MESSAGE_RATE_LIMITED` | The deal chat is at its limit. Nothing was shipped |

You get `milestone.shipped`.

## Confirm receipt

`POST /v1/enterprise/platform/deals/:id/milestones/:mid/confirm`

Confirms receipt for the buyer: `shipped` to `release_pending`. With the default `confirm_delay_minutes` of 0 the money is released in the same call and the answer has `status: "released"`. With a wait, the milestone stays `release_pending` until `release_at`, and the buyer can stop it by opening a dispute. Webhooks can arrive in either order: act on `milestone.released` (or the `status` in this answer).

- **Scope:** `orders:confirm`. Off by default; RekberPay must allow it in your terms.
- **Rate limit:** 30 a minute per key

Send an empty JSON object or no body.

```bash
curl -X POST "https://api.rekberpay.com/v1/enterprise/platform/deals/3e4f5a6b-7c8d-4e9f-a0b1-c2d3e4f5a6b7/milestones/4f5a6b7c-8d9e-4fa0-b1c2-d3e4f5a6b7c8/confirm" \
  -H "Authorization: Bearer rpe_test_xxx" \
  -H "Idempotency-Key: 93a4b5c6-d7e8-43f4-a506-718293a4b5c6" \
  -H "Content-Type: application/json" \
  -d '{}'
```

`200 OK`, for a workspace with a wait set (trimmed)

```json
{
    "success": true,
    "data": {
        "id": "4f5a6b7c-8d9e-4fa0-b1c2-d3e4f5a6b7c8",
        "status": "release_pending",
        "amount": 1000000,
        "payout_amount": 990000,
        "shipped_at": "2026-10-21T09:00:00.000Z",
        "received_at": "2026-10-22T04:00:00.000Z",
        "received_by": "partner",
        "auto_release_at": null,
        "release_at": "2026-10-22T10:00:00.000Z",
        "released_at": null,
        "release_notice_url": "https://rekberpay.com/release/<release-token>"
    }
}
```

`release_notice_url` appears only in Sandbox with a wait set: it is the page the buyer would get by email.

| Status | Code | Cause |
|--------|------|-------|
| `400` | `INVALID_BODY` | The body is not empty |
| `404` | `NOT_FOUND` | No such order or milestone |
| `409` | `INVALID_STATE` | Only a `shipped` milestone can be confirmed |
| `409` | `USER_NOT_AVAILABLE` | The buyer is no longer linked to you |

## Extend the automatic release

`POST /v1/enterprise/platform/deals/:id/milestones/:mid/extend`

The buyer's one extension of the automatic release (one extension of 48 hours by default; RekberPay sets both), asked through you. The new clock counts from `auto_release_at` or from now, whichever is later. Send an empty body. The answer is the milestone.

- **Scope:** `orders`
- **Rate limit:** 60 a minute per key

```bash
curl -X POST "https://api.rekberpay.com/v1/enterprise/platform/deals/3e4f5a6b-7c8d-4e9f-a0b1-c2d3e4f5a6b7/milestones/4f5a6b7c-8d9e-4fa0-b1c2-d3e4f5a6b7c8/extend" \
  -H "Authorization: Bearer rpe_test_xxx" \
  -H "Idempotency-Key: a4b5c6d7-e8f9-4405-b617-8293a4b5c6d7" \
  -H "Content-Type: application/json" \
  -d '{}'
```

| Status | Code | Cause |
|--------|------|-------|
| `400` | `INVALID_BODY` | The body is not empty |
| `404` | `NOT_FOUND` | No such order or milestone |
| `409` | `NOT_EXTENDABLE` | Only a `shipped` milestone can be extended |
| `409` | `NO_ACTIVE_TIMER` | No running automatic release |
| `409` | `EXTEND_LIMIT_REACHED` | Already extended the most times allowed |
| `409` | `EXTEND_DISABLED` | Extensions are not available |

You get `milestone.extended`.

## Advance a milestone timer (Sandbox)

`POST /v1/enterprise/platform/deals/:id/milestones/:mid/simulate/advance-time`

Runs a Sandbox timer out now, so you do not wait 72 hours:

- `shipped`: released like the automatic release (`received_by: "auto"`, `milestone.auto_released`).
- `release_pending`: released like the end of your confirm wait (`received_by: "partner"`, `milestone.released`).
- `paid`: refunded like the no-ship refund (`milestone.auto_refunded`), only while the no-ship refund is on.

The seller's test partner balance grows by `payout_amount`. Answers `404` in Live. Send an empty body. The answer is the milestone.

- **Scope:** `orders`
- **Rate limit:** 30 a minute per key

```bash
curl -X POST "https://api.rekberpay.com/v1/enterprise/platform/deals/3e4f5a6b-7c8d-4e9f-a0b1-c2d3e4f5a6b7/milestones/4f5a6b7c-8d9e-4fa0-b1c2-d3e4f5a6b7c8/simulate/advance-time" \
  -H "Authorization: Bearer rpe_test_xxx" \
  -H "Idempotency-Key: d7e8f90a-1b2c-4738-a94a-b5c6d7e8f90a" \
  -H "Content-Type: application/json" \
  -d '{}'
```

`200 OK` (trimmed)

```json
{
    "success": true,
    "data": {
        "id": "4f5a6b7c-8d9e-4fa0-b1c2-d3e4f5a6b7c8",
        "status": "released",
        "payout_amount": 990000,
        "received_at": "2026-10-21T09:30:00.000Z",
        "received_by": "auto",
        "released_at": "2026-10-21T09:30:00.000Z"
    }
}
```

| Status | Code | Cause |
|--------|------|-------|
| `400` | `INVALID_BODY` | The body is not empty |
| `404` | `NOT_FOUND` | A Live request, or no such order or milestone |
| `409` | `INVALID_STATE` | Any other status, `disputed` included, or a `paid` milestone while the no-ship refund is off |
