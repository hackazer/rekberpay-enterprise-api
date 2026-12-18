# Platform orders and checkout

Base path: `https://api.rekberpay.com/v1/enterprise/platform`. Every write needs `write` on the key and an `Idempotency-Key`. The errors every Platform route can answer are listed in [settings.md](settings.md).

An order is a deal between two active users of yours, with 1 to 20 milestones. Each milestone is paid, shipped and released on its own. The price is fixed when you create the order: to change it, cancel the unpaid milestone or order and create a new one.

Guides: [Run a marketplace order end to end](https://docs.rekberpay.com/guides/platform-marketplace-order), [Checkout for buyers](https://docs.rekberpay.com/guides/platform-checkout).

**Statuses.** Deal: `awaiting_funding`, `funded`, `in_progress`, `disputed`, `completed`, `cancelled`. Milestone: `awaiting_payment`, `paid`, `shipped`, `received`, `release_pending`, `released`, `disputed`, `refunded`, `cancelled`.

## Create an order

`POST /v1/enterprise/platform/deals`

- **Scope:** `orders`
- **Rate limit:** 60 a minute per key

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `buyer_ref` | string | Yes | The buyer's `partner_user_ref`. Must be an active link |
| `seller_ref` | string | Yes | The seller's `partner_user_ref`. Another person than the buyer |
| `title` | string | Yes | 2 to 180 characters, without `<`, `>` or `"` |
| `partner_order_ref` | string | Yes | Your order id, 1 to 128 characters. Unique in your workspace, so a retry can never open a second order |
| `milestones` | array | Yes | 1 to 20 items `{ title, amount }`: title 2 to 180 characters, amount a whole rupiah from 10,000 to 50,000,000,000 |
| `fee_bearer` | string | No | `buyer`, `seller` or `split`. Default: your `default_fee_bearer` |
| `fee_split_buyer_pct` | integer | No | 0 to 100, the buyer's share, with `split` only. Left out with `split`: your `default_split_buyer_pct` |
| `partner_fee_bp` | integer | No | Your own commission in basis points (100 is 1%), 0 to 1000. Above the limit RekberPay set for you (0 until agreed): `422 PARTNER_FEE_NOT_ALLOWED`. Above 1000: `400 INVALID_BODY` |
| `metadata` | object | No | Up to 20 string values. Keys 1 to 40 letters, digits, `.`, `-` or `_`; values up to 500 characters |

```bash
curl -X POST "https://api.rekberpay.com/v1/enterprise/platform/deals" \
  -H "Authorization: Bearer rpe_test_xxx" \
  -H "Idempotency-Key: 5f607182-93a4-4fb0-a1c2-3d4e5f607182" \
  -H "Content-Type: application/json" \
  -d '{
    "buyer_ref": "buyer-1001",
    "seller_ref": "seller-2001",
    "title": "Custom teak desk",
    "partner_order_ref": "ORD-55020",
    "milestones": [
      { "title": "Deposit", "amount": 1000000 },
      { "title": "Final payment", "amount": 500000 }
    ],
    "fee_bearer": "split",
    "fee_split_buyer_pct": 50,
    "metadata": { "listing_id": "L-88123" }
  }'
```

`201 Created` (second milestone trimmed)

```json
{
    "success": true,
    "data": {
        "id": "3e4f5a6b-7c8d-4e9f-a0b1-c2d3e4f5a6b7",
        "reference": "DEAL-2026-0042",
        "partner_order_ref": "ORD-55020",
        "title": "Custom teak desk",
        "status": "awaiting_funding",
        "is_test": true,
        "buyer_ref": "buyer-1001",
        "seller_ref": "seller-2001",
        "currency": "IDR",
        "total_amount": 1500000,
        "funded_amount": 0,
        "released_amount": 0,
        "fee_bearer": "split",
        "fee_split_buyer_pct": 50,
        "platform_fee": 30000,
        "buyer_fee": 15000,
        "seller_fee": 15000,
        "fees": {
            "service_fee": { "total": 30000, "buyer": 15000, "seller": 15000 },
            "rekberpay_fee": { "total": 30000, "buyer": 15000, "seller": 15000 },
            "partner_fee": { "bp": 0, "total": 0, "buyer": 0, "seller": 0 }
        },
        "metadata": { "listing_id": "L-88123" },
        "milestones": [
            {
                "id": "4f5a6b7c-8d9e-4fa0-b1c2-d3e4f5a6b7c8",
                "sequence": 1,
                "title": "Deposit",
                "status": "awaiting_payment",
                "amount": 1000000,
                "buyer_fee": 10000,
                "seller_fee": 10000,
                "fees": {
                    "service_fee": { "total": 20000, "buyer": 10000, "seller": 10000 },
                    "rekberpay_fee": { "total": 20000, "buyer": 10000, "seller": 10000 },
                    "partner_fee": { "bp": 0, "total": 0, "buyer": 0, "seller": 0 }
                },
                "funding_amount": 1010000,
                "payout_amount": 990000,
                "refund_amount": null,
                "paid_at": null,
                "courier": null,
                "tracking_number": null,
                "shipped_at": null,
                "received_at": null,
                "received_by": null,
                "auto_release_at": null,
                "release_at": null,
                "released_at": null,
                "extend_count": 0,
                "disputed_at": null
            }
        ],
        "created_at": "2026-10-21T08:00:00.000Z",
        "updated_at": "2026-10-21T08:00:00.000Z"
    }
}
```

- `funding_amount` is what the buyer pays for the milestone: `amount` plus `buyer_fee`. The payment method fee comes on top at checkout.
- `payout_amount` is what the seller gets on release: `amount` minus `seller_fee`.
- `platform_fee`, `buyer_fee` and `seller_fee` are the whole service fee. `fees` (on the order and on each milestone) splits it into the RekberPay part and your commission; buyers and sellers never see that split.
- The RekberPay fee follows your terms in [`GET /settings`](settings.md) (by default 2% with a Rp2.500 minimum). Read the fee from the order, never compute it yourself.

| Status | Code | Cause |
|--------|------|-------|
| `400` | `INVALID_BODY` | A field is missing or not valid. `details.issues` gives each problem with its path, for example `milestones.1.amount` |
| `400` | `INVALID_MILESTONES` | No milestone, too many, or an amount out of range. Carries `milestone_index` |
| `400` | `INVALID_FEE_ALLOCATION` | `fee_split_buyer_pct` without `split`, or out of range |
| `404` | `USER_NOT_FOUND` | No active user with this `buyer_ref` or `seller_ref` (see `field`) |
| `409` | `DUPLICATE_ORDER_REF` | An order with this `partner_order_ref` exists |
| `409` | `DAILY_CAP_REACHED` | The order would pass your daily cap (orders created today, WIB day, in this mode, cancelled ones left out). Carries `daily_cap_idr` and `used_today_idr`. Only when you have a cap |
| `409` | `DEAL_CREATE_BUSY` | Another order is being created at the same moment. Retry |
| `422` | `SAME_PARTY` | The buyer and the seller are the same person |
| `422` | `USER_NOT_AVAILABLE` | The buyer or seller cannot take part in a new order |
| `422` | `LIMIT_EXCEEDED` | A person without KYC cannot take an order this size. Carries `party` and `reason` |
| `422` | `FEE_EXCEEDS_AMOUNT` | A milestone is too small for the seller's fee share |
| `422` | `PARTNER_FEE_NOT_ALLOWED` | `partner_fee_bp` is above your limit |
| `423` | `NEW_ORDERS_PAUSED` | Live only: RekberPay paused new Live orders for your workspace |

You get `deal.created`.

## Get an order

`GET /v1/enterprise/platform/deals/:id`

The deal with all its milestones. Use it to check a status after a missed webhook. Both order reads add the chat counts: `unread: { buyer, seller, partner }` on the order and `messages_since_seq` on each milestone. This call also adds `chat_open` and `chat_closes_at`.

- **Scope:** `orders`
- **Rate limit:** 120 a minute per key

```bash
curl "https://api.rekberpay.com/v1/enterprise/platform/deals/3e4f5a6b-7c8d-4e9f-a0b1-c2d3e4f5a6b7" \
  -H "Authorization: Bearer rpe_test_xxx"
```

`200 OK`: the order as above, with the chat fields. Any id outside your workspace or mode answers `404`.

| Status | Code | Cause |
|--------|------|-------|
| `404` | `NOT_FOUND` | No such order in your workspace and mode |

## List orders

`GET /v1/enterprise/platform/deals`

Newest first, in the key's mode. Page with `before`.

- **Scope:** `orders`
- **Rate limit:** 120 a minute per key

| Query | Type | Description |
|-------|------|-------------|
| `user` | string | Only orders where this `partner_user_ref` is the buyer or the seller |
| `status` | string | A deal status |
| `before` | UUID | The id of the last order of the previous page (`pagination.next_before`) |
| `limit` | integer | 1 to 50, default 20 |

```bash
curl "https://api.rekberpay.com/v1/enterprise/platform/deals?user=seller-2001&status=awaiting_funding&limit=20" \
  -H "Authorization: Bearer rpe_test_xxx"
```

`200 OK`

```json
{
    "success": true,
    "data": [
        { "id": "3e4f5a6b-7c8d-4e9f-a0b1-c2d3e4f5a6b7", "partner_order_ref": "ORD-55020", "status": "awaiting_funding" }
    ],
    "pagination": { "limit": 20, "has_more": false, "next_before": null }
}
```

Each item in `data` is a full order with `unread` and `messages_since_seq` (trimmed here), but without `chat_open` and `chat_closes_at`. A `limit` outside 1 to 50 is refused, not clamped.

| Status | Code | Cause |
|--------|------|-------|
| `400` | `INVALID_QUERY` | A query value is not valid |

## Cancel an order

`POST /v1/enterprise/platform/deals/:id/cancel`

Cancels an order before any milestone is paid. Every unpaid milestone becomes `cancelled`. After a payment, open a [dispute](disputes.md) instead.

- **Scope:** `orders`
- **Rate limit:** 60 a minute per key

```bash
curl -X POST "https://api.rekberpay.com/v1/enterprise/platform/deals/3e4f5a6b-7c8d-4e9f-a0b1-c2d3e4f5a6b7/cancel" \
  -H "Authorization: Bearer rpe_test_xxx" \
  -H "Idempotency-Key: 60718293-a4b5-40c1-b2d3-4e5f60718293"
```

`200 OK`: the order with `"status": "cancelled"`. You get `deal.cancelled`.

| Status | Code | Cause |
|--------|------|-------|
| `404` | `NOT_FOUND` | No such order |
| `409` | `INVALID_STATE` | A milestone is already paid, or the order is already cancelled |
| `409` | `PAYMENT_IN_PROGRESS` | A checkout payment can still land. Wait until it is confirmed or expires |

## Cancel a milestone

`POST /v1/enterprise/platform/deals/:id/milestones/:mid/cancel`

Cancels one milestone that is still `awaiting_payment`, also when others are paid. Send an empty body. The answer is the order (without the chat fields). There is no milestone event; if nothing else is left, you get `deal.cancelled`.

- **Scope:** `orders`
- **Rate limit:** 60 a minute per key

```bash
curl -X POST "https://api.rekberpay.com/v1/enterprise/platform/deals/3e4f5a6b-7c8d-4e9f-a0b1-c2d3e4f5a6b7/milestones/9a0b1c2d-3e4f-4a5b-8c6d-7e8f9a0b1c2d/cancel" \
  -H "Authorization: Bearer rpe_test_xxx" \
  -H "Idempotency-Key: 8293a4b5-c6d7-42e3-94f5-60718293a4b5"
```

| Status | Code | Cause |
|--------|------|-------|
| `400` | `INVALID_BODY` | The body is not empty |
| `404` | `NOT_FOUND` | No such order or milestone |
| `409` | `INVALID_STATE` | Already paid or cancelled |
| `409` | `PAYMENT_IN_PROGRESS` | A checkout payment on this milestone can still land |

## Get a checkout link

`POST /v1/enterprise/platform/deals/:id/milestones/:mid/checkout`

A RekberPay checkout URL for one milestone, valid for 30 minutes. Send the buyer there; no sign-in is needed. The link starts one payment. A milestone counts toward the non-KYC limits from checkout or payment, never from order creation. Sandbox orders skip the non-KYC check.

- **Scope:** `orders`
- **Rate limit:** 60 a minute per key

```bash
curl -X POST "https://api.rekberpay.com/v1/enterprise/platform/deals/3e4f5a6b-7c8d-4e9f-a0b1-c2d3e4f5a6b7/milestones/4f5a6b7c-8d9e-4fa0-b1c2-d3e4f5a6b7c8/checkout" \
  -H "Authorization: Bearer rpe_test_xxx" \
  -H "Idempotency-Key: 718293a4-b5c6-41d2-83e4-5f60718293a4"
```

`201 Created`

```json
{
    "success": true,
    "data": {
        "url": "https://rekberpay.com/checkout/p/<checkout-token>",
        "expires_at": "2026-10-21T08:40:00.000Z"
    }
}
```

| Status | Code | Cause |
|--------|------|-------|
| `404` | `NOT_FOUND` | No such order or milestone |
| `409` | `INVALID_STATE` | The milestone is not waiting for payment |
| `409` | `USER_NOT_AVAILABLE` | The buyer is no longer linked to you |
| `422` | `USER_NOT_AVAILABLE` | The buyer or the seller is suspended or closing their account |
| `422` | `LIMIT_EXCEEDED` | No room left in the non-KYC limits. `reason` is `NONKYC_LIMIT_AMOUNT`, `NONKYC_LIMIT_DAILY` or `NONKYC_LIMIT_LIFETIME` |

You get `milestone.paid` when the buyer has paid.

## Simulate a payment (Sandbox)

`POST /v1/platform/checkout/:token/simulate`

Pays a Sandbox milestone with test money. Note the path: it is the buyer checkout API, not under `/enterprise`. **Send no API key**: the checkout token is the only credential, and the call spends it like a real payment. The token is the part of the checkout `url` after `/checkout/p/`. Limited to 20 calls a minute per IP.

```bash
CHECKOUT_URL="<the url from the checkout answer>"
CHECKOUT_TOKEN=${CHECKOUT_URL##*/checkout/p/}
curl -X POST "https://api.rekberpay.com/v1/platform/checkout/$CHECKOUT_TOKEN/simulate"
```

`200 OK`

```json
{
    "success": true,
    "data": {
        "milestone_status": "paid",
        "is_test": true
    }
}
```

| Status | Code | Cause |
|--------|------|-------|
| `404` | `NOT_FOUND` | A Live order. Only Sandbox orders can be simulated |
| `409` | `CHECKOUT_USED` | This token already started a payment |
| `409` | `CHECKOUT_CHANGED` | The order changed after the link was made |
| `409` | `INVALID_STATE` | The milestone is not waiting for payment |
| `410` | `LINK_EXPIRED` | The token is invalid or expired |
| `422` | `USER_NOT_AVAILABLE` | The buyer or the seller is suspended or closing |
| `423` | `PLATFORM_FROZEN` | RekberPay paused your Platform access |
| `429` | `RATE_LIMITED` | More than 20 calls a minute from this IP |

## Not covered here

`GET /deals/:id/invoice`, `GET /deals/:id/milestones/:mid/tracking`, ratings and the deal chat are in the [Platform API reference](https://docs.rekberpay.com/reference/enterprise-platform#get-an-invoice).
