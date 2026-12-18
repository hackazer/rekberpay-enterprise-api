# Platform webhooks

Platform events use the same endpoints, envelope, signature and retries as every enterprise webhook. Read [Webhooks in the main README](../../README.md#webhooks) first: it has the headers, the verification steps and the retry schedule. A webhook subscribed to `*` gets Platform events too.

## Events

| Event | When |
|-------|------|
| `platform.user.linked` | You created an account, or a person accepted your link request |
| `platform.user.consent_declined` | A person declined your link request |
| `platform.user.claimed` | A person claimed an account you created |
| `platform.user.unlinked` | A link was revoked: by you, by the person, or by RekberPay |
| `platform.user.kyc_updated` | A linked person's KYC status changed |
| `platform.user.balance_scope_changed` | The person changed how much of their balance you may manage |
| `platform.user.deletion_requested`, `platform.user.deletion_cancelled`, `platform.user.deleted` | Account deletion steps |
| `bank_account.added` | A payout bank account was added (only the last 4 digits are sent) |
| `deal.created`, `deal.cancelled` | An order was created or cancelled |
| `milestone.paid` | The buyer paid a milestone |
| `milestone.shipped` | A milestone was shipped |
| `milestone.delivered` | RekberPay's tracking saw the parcel as delivered |
| `milestone.received` | The buyer confirmed receipt on RekberPay |
| `milestone.release_pending` | You confirmed receipt and the release waits `confirm_delay_minutes` |
| `milestone.released` | The seller was paid after the buyer's confirm, your confirm, or a dispute decision |
| `milestone.auto_released` | The automatic release paid the seller |
| `milestone.auto_refunded` | The seller did not ship in time, so the buyer got the money back |
| `milestone.release_reversed` | The buyer's payment was taken back after a release, split or refund (chargeback) |
| `milestone.extended` | The automatic release was extended |
| `dispute.opened`, `dispute.evidence_added`, `dispute.resolved` | Dispute steps. `dispute.resolved` has `outcome`: `release`, `refund`, `split` or `resume` |
| `withdrawal.requested`, `withdrawal.settled`, `withdrawal.failed`, `withdrawal.returned` | Withdrawal steps |
| `rating.created`, `rating.published`, `rating.hidden` | Ratings |
| `message.created` | A deal chat message was written |
| `deposit.required`, `deposit.paid`, `deposit.applied`, `deposit.returned` | Your chargeback deposit with RekberPay |

## What every Platform payload has

- People appear only as your refs (`buyer_ref`, `seller_ref`, `partner_user_refs`, `rater_ref`, `ratee_ref`). Never a RekberPay user id, email, ID number or full bank account number.
- `data.next` holds the event's fields plus `account_id`, `key_id` (the key that made the call, or `null` when a person or RekberPay acted) and `is_test`.
- `data.previous` is `null`, or holds the one or two keys the event moved from.
- Your order id is `partner_order_ref` inside `data.next`, never at the top level. `deal_id` is the order's UUID.
- `entity_type` is `platform_user`, `milestone`, `deal`, `withdrawal`, `rating`, `message` or `deposit`.
- Ignore keys you do not know. RekberPay may add fields.

## Example: `milestone.released`

```json
{
    "id": "10000011-5a6b-4c7d-8e9f-a0b1c2d3e4f5",
    "seq": 1857,
    "event": "milestone.released",
    "account_id": "c2d3e4f5-a6b7-4c8d-9e0f-1a2b3c4d5e6f",
    "entity_type": "milestone",
    "entity_id": "4f5a6b7c-8d9e-4fa0-b1c2-d3e4f5a6b7c8",
    "deal_id": "3e4f5a6b-7c8d-4e9f-a0b1-c2d3e4f5a6b7",
    "amount": 1000000,
    "summary": "Released DEAL-2026-0042 / Deposit (partner)",
    "occurred_at": "2026-10-21T09:30:00.000Z",
    "livemode": false,
    "data": {
        "previous": { "status": "release_pending" },
        "next": {
            "status": "released",
            "partner_order_ref": "ORD-55020",
            "buyer_ref": "buyer-1001",
            "seller_ref": "seller-2001",
            "amount": 1000000,
            "buyer_fee": 10000,
            "seller_fee": 10000,
            "payout_amount": 990000,
            "fee_revenue": 20000,
            "deal_status": "in_progress",
            "received_by": "partner",
            "account_id": "c2d3e4f5-a6b7-4c8d-9e0f-1a2b3c4d5e6f",
            "key_id": "d3e4f5a6-b7c8-4d9e-8f10-2b3c4d5e6f70",
            "is_test": true
        }
    }
}
```

`received_by` is `buyer`, `partner` (your confirm), `auto` or `admin` (a dispute decision). With a partner commission the payload also carries `partner_commission`, `rekberpay_fee`, `partner_fee`, `partner_fee_buyer` and `partner_fee_seller`.

The fields of every event: [Platform webhook events](https://docs.rekberpay.com/reference/enterprise-platform#webhook-events).

## Order of events in one Sandbox order

| Step | Events |
|------|--------|
| Create buyer and seller | `platform.user.linked` |
| KYC submit and simulate | `platform.user.kyc_updated` (twice) |
| Add bank account | `bank_account.added` |
| Create order | `deal.created` |
| Simulate payment | `milestone.paid` |
| Ship | `milestone.shipped` |
| Advance time | `milestone.auto_released` |
| Withdraw | `withdrawal.requested`, `withdrawal.settled` |

Deliveries can arrive out of order. Use `seq`, or read the order with `GET /deals/:id` before you act.
