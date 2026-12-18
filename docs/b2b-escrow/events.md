# Events feed and webhook log

Base path: `https://api.rekberpay.com/v1/enterprise`. These calls need only the `read` scope and any role. They work the same for B2B and Platform events. Webhook signing, payloads and retries are in [Webhooks in the main README](../../README.md#webhooks).

## Read the event feed

`GET /v1/enterprise/events`

Every change in the workspace is written to an append-only feed. Each event has a `seq` that only goes up (with gaps). Remember the highest `seq` you processed and ask for everything after it. The key decides the mode: a `rpe_test_` key reads the Sandbox feed, a `rpe_live_` key the Live feed. Keep one stored `seq` per mode.

| Query | Description |
|-------|-------------|
| `after` | Events with `seq` above this, oldest first (the default order). Use it to poll |
| `order` | `asc` (default) or `desc` |
| `before` | With `order=desc`: events with `seq` below this, newest first. `after` is ignored with `order=desc` |
| `limit` | 1 to 100, default 50 |
| `deal_id` | Only one deal (a UUID) |
| `event` | Only one event name, for example `milestone.released` (lowercase words joined by dots, at most 48 characters) |

```bash
curl "https://api.rekberpay.com/v1/enterprise/events?after=140563&limit=50" \
  -H "Authorization: Bearer rpe_test_xxx"
```

`200 OK` (one item)

```json
{
    "success": true,
    "data": {
        "items": [
            {
                "seq": 140565,
                "id": "eeeeeee7-eeee-4eee-8eee-eeeeeeeeeeee",
                "event": "milestone.released",
                "entity_type": "milestone",
                "entity_id": "55555557-5555-4555-8555-555555555555",
                "deal_id": "44444447-4444-4444-8444-444444444444",
                "deal_reference": "DEAL-2026-0011",
                "actor": { "id": "33333333-3333-4333-8333-333333333333", "name": "Dimas Hidayat" },
                "actor_label": null,
                "amount": 150000000,
                "summary": "Released DEAL-2026-0011 / Moulds delivered and inspected in 1 payout",
                "created_at": "2026-10-13T14:33:16.634Z",
                "livemode": false
            }
        ],
        "next_after": 140565
    }
}
```

- Process the items in order, then store `next_after` (the `seq` of the last item returned, not plus 1) and send it as `after` next time. `after` is exclusive, so never add 1 yourself.
- When nothing is new, `items` is empty and `next_after` repeats your `after`.
- If a page comes back full, poll again at once. Otherwise every 15 to 60 seconds is plenty.
- The first time, read `?order=desc&limit=3` to learn where the feed is now. A `desc` answer carries `next_after` (the highest `seq` on the page, `0` when empty: poll from there) and `next_before` (send it as `before` for the next older page, `null` when there is no more history).
- The feed holds every workspace event, including a few that are never sent to webhooks (for example `counterparty.kyb_reset`, `api_key.revoked` or webhook management events). Skip names you do not know.
- Feed items have the same `id` and `seq` as webhook payloads, so deduplicate on `id` when you use both. Feed items call the time `created_at` and have no `data.previous` or `data.next`.
- Save the new `seq` in the same database transaction as the changes you made, so a crash never skips or repeats work.

| Status | Code | Cause |
|--------|------|-------|
| `400` | `INVALID_QUERY` | `order`, `limit`, `deal_id` or `event` not valid. `limit` outside 1 to 100 is refused, not clamped |

Guide: [Polling events](https://docs.rekberpay.com/guides/polling-events).

## List webhooks

`GET /v1/enterprise/webhooks`

The webhook endpoints of the key's mode. A key can read them but cannot add, change, test, rotate or delete them (`403 KEY_NOT_ALLOWED`); that stays in the dashboard. The two webhook reads share a budget of 60 calls a minute per member.

```bash
curl "https://api.rekberpay.com/v1/enterprise/webhooks" \
  -H "Authorization: Bearer rpe_test_xxx"
```

`200 OK`

```json
{
    "success": true,
    "data": [
        {
            "id": "7777777a-7777-4777-8777-777777777777",
            "url": "https://example.com/rekberpay/webhooks",
            "description": "ERP sync",
            "events": ["deal.created", "disbursement.settled", "milestone.released"],
            "status": "active",
            "paused_reason": null,
            "secret_fingerprint": "3fa1c09b",
            "failure_count": 0,
            "last_delivery_at": null,
            "last_delivery_status": null,
            "last_response_code": null,
            "created_at": "2026-10-13T14:33:16.731Z",
            "updated_at": "2026-10-13T14:33:16.731Z",
            "livemode": false
        }
    ]
}
```

`status` is `active` or `paused` (`paused_reason` `failures` or `manual`). The secret itself is never returned.

## List deliveries

`GET /v1/enterprise/webhooks/:id/deliveries`

The delivery log of one endpoint, newest first. Delivered rows are kept 30 days, failed rows 90 days. `pagination.total` counts at most 10,000 rows.

| Query | Description |
|-------|-------------|
| `page`, `limit` | Default 1 and 20. `limit` 1 to 50 |

```bash
curl "https://api.rekberpay.com/v1/enterprise/webhooks/7777777a-7777-4777-8777-777777777777/deliveries?limit=5" \
  -H "Authorization: Bearer rpe_test_xxx"
```

`200 OK`

```json
{
    "success": true,
    "data": [
        {
            "id": "9999999a-9999-4999-8999-999999999999",
            "event": "webhook.test",
            "event_seq": null,
            "status": "pending",
            "attempts": 0,
            "next_attempt_at": "2026-10-13T14:33:16.747Z",
            "response_code": null,
            "response_body": null,
            "last_error": null,
            "duration_ms": null,
            "delivered_at": null,
            "created_at": "2026-10-13T14:33:16.747Z"
        }
    ],
    "pagination": { "page": 1, "limit": 5, "total": 1, "total_pages": 1 }
}
```

| Field | Meaning |
|-------|---------|
| `status` | `pending` (waiting for its next try, or queued on a paused webhook), `delivered` or `failed` |
| `response_code`, `response_body` | What your server answered, the body cut to 500 characters |
| `last_error` | Why the last try failed when there was no answer, for example a timeout |

| Status | Code | Cause |
|--------|------|-------|
| `404` | `NOT_FOUND` | No such webhook in the key's mode |
