# RekberPay Enterprise API

RekberPay is an Indonesian escrow (rekber) service: the buyer's money is held by a payment partner until the deal is done, and RekberPay forwards the release, refund and payout instructions. Enterprise adds two products on one API: **B2B escrow** for milestone deals between two businesses, and the **Platform API** for marketplaces whose buyers and sellers pay each other.

- RekberPay: https://rekberpay.com
- Enterprise: https://enterprise.rekberpay.com/
- Platform API: https://enterprise.rekberpay.com/platform-api
- B2B escrow: https://enterprise.rekberpay.com/b2b-escrow
- Full documentation: https://docs.rekberpay.com

This repository is a short guide, an endpoint reference for the calls you make with a workspace API key, runnable Node.js and Python examples and a Postman collection. The full docs at https://docs.rekberpay.com stay the source of truth.

## Contents

- [Which product do I need?](#which-product-do-i-need)
- [Base URL](#base-url)
- [Authentication](#authentication)
- [Sandbox and Live](#sandbox-and-live)
- [Idempotency](#idempotency)
- [Errors](#errors)
- [Rate limits](#rate-limits)
- [Webhooks](#webhooks)
- [Polling events](#polling-events)
- [Endpoint index](#endpoint-index)
- [Examples and Postman](#examples-and-postman)

Endpoint pages:

- B2B escrow: [counterparties and payout accounts](docs/b2b-escrow/counterparties.md), [deals and milestones](docs/b2b-escrow/deals-and-milestones.md), [funding, approvals and release](docs/b2b-escrow/funding-and-release.md), [events and webhook log](docs/b2b-escrow/events.md)
- Platform API: [settings](docs/platform/settings.md), [users](docs/platform/users.md), [KYC](docs/platform/kyc.md), [orders and checkout](docs/platform/orders-and-checkout.md), [shipping and release](docs/platform/shipping-and-release.md), [disputes](docs/platform/disputes.md), [balances and withdrawals](docs/platform/balances-and-withdrawals.md), [webhooks](docs/platform/webhooks.md)

## Which product do I need?

| Your job | Product | Paths |
|----------|---------|-------|
| Pay your own suppliers or contractors, or run a deal with another business, with deliveries, approvals and milestone payouts | B2B escrow | `/v1/enterprise/counterparties`, `/deals`, `/approvals`, `/payout-instructions`, `/payouts` |
| Run a marketplace where your users pay each other and stay on your site | Platform API | `/v1/enterprise/platform/*` |

Both products live in the same Enterprise workspace. They share the team, the API keys, the webhooks, the Sandbox and the event feed, so you can use them side by side.

**B2B escrow.** You add the company you pay (a counterparty) and its bank account (a payout instruction), create a deal with 1 to 20 milestones, fund it, and release each milestone after the delivery is approved. Large amounts need two approvers (four-eyes). Guide: [Milestone deal](https://docs.rekberpay.com/guides/enterprise-milestone-deal).

**Platform API.** You create your buyers and sellers as RekberPay users under your own refs, open an order, send the buyer to a RekberPay checkout link, report shipping, and the money goes to the seller's partner balance when the buyer confirms, when you confirm, or when the automatic release runs out. Sellers withdraw to their bank. RekberPay's mediation team decides disputes, unless RekberPay lets you decide your own. Guide: [Platform mode](https://docs.rekberpay.com/guides/platform-overview).

## Base URL

```
https://api.rekberpay.com/v1
```

Every enterprise path starts with `/v1/enterprise`. Sandbox and Live use the same URL; the key decides the mode. Answers are JSON. A success looks like `{ "success": true, "data": ... }` and every enterprise answer carries `Cache-Control: private, no-store`. Money is whole rupiah (IDR integers).

## Authentication

Send a **workspace API key** as a bearer token:

```http
Authorization: Bearer rpe_test_xxx
```

An admin or owner creates keys in the dashboard (Developers, API keys). A key is shown once. Keys cannot be created, listed or revoked with a key: that stays a dashboard action, so a leaked key cannot mint more.

**What a key is.**

- It belongs to one workspace and one mode. `rpe_test_` keys act in Sandbox, `rpe_live_` keys in Live. A key made before modes existed starts with `rpe_`.
- It acts as the member who created it, with that member's current role. If the creator leaves the workspace, the key stops working (`401 INVALID_TOKEN`). If the creator's account is suspended, calls answer `403 SUSPENDED`.
- It works only under `/v1/enterprise`. Anywhere else it answers `401 WORKSPACE_KEY_ONLY`.
- It is for servers only. A request with a browser `Origin` or `Sec-Fetch-Site` header is refused with `403 KEY_IN_BROWSER`. Never put a key in a web page or a mobile app.
- Up to 10 active keys per mode.

**Scopes.**

| Scope | Gives |
|-------|-------|
| `read` | Every `GET`. Always on. A key with `read` only acts as a `viewer` |
| `write` | Any change. The key then acts with its creator's role |
| `users`, `kyc`, `orders`, `orders:confirm`, `balance:read`, `withdraw`, `ratings`, `messages` | Platform API scopes. Each Platform route names the one it needs |

A read-only key that tries to write gets `403 SCOPE_REQUIRED`.

On the Platform API a key needs the scope on the key, the scope in your Platform terms (`allowed_scopes` in [`GET /settings`](docs/platform/settings.md)), and a creator whose role still allows it: `operator` or higher for `users`, `orders`, `kyc`, `ratings` and `messages`; `finance` or higher for `orders:confirm`, `balance:read` and `withdraw`. `orders:confirm` is off by default; RekberPay must allow it first.

On B2B routes the creator's role decides: `operator` creates deals and counterparties and delivers milestones, `finance` decides approvals, releases, funds in Sandbox and manages payout instructions.

**Routes a key may never call** (`403 KEY_NOT_ALLOWED`): `/me`, `/invites`, `/notifications`, `/api-keys`, the API request log, and any write to `/members`, `/settings` or `/webhooks`. A key can read webhooks and their delivery log. A few other dashboard actions (for example the invoice branding and the profile switch of the Platform settings) also refuse a key, with `403 KEY_NOT_ALLOWED` or `403 SESSION_REQUIRED`.

**IP allowlist.** A key can carry up to 20 IP addresses or CIDR ranges (IPv4 or IPv6). A call from any other address answers `401 KEY_IP_NOT_ALLOWED`. You set the list on the key in the dashboard.

- In Sandbox, and for any key without a Platform scope, the list is optional and self-serve.
- A **Live key with a Platform scope** needs a list that RekberPay approved. Until then every Live Platform call answers `403 IP_ALLOWLIST_REQUIRED`. Your approved list keeps working while a newer request waits.

Guide: [Keep your keys safe](https://docs.rekberpay.com/guides/platform-keep-your-keys-safe).

## Sandbox and Live

| | Sandbox | Live |
|---|---------|------|
| Key prefix | `rpe_test_` | `rpe_live_` |
| Money | Test money only. No payment is charged and no payout reaches a bank | Real money, held by the payment partner |
| Available | From the first day, before business verification | After your business verification (KYB) is approved |
| Emails | None go to your users or counterparties. On the Platform API the link an email would carry comes back in the API answer | Sent by RekberPay |
| Shortcuts | Fund deals, pay checkouts, settle KYC, skip timers | None. The shortcuts answer `404` or `409` |
| Platform IP rule | No requirement | Approved IP allowlist on Platform keys |

**Sandbox never affects Live.** Every read and write stays in the key's mode. Sandbox deals, users, balances, bank accounts and withdrawals never show in Live, and the reverse. Webhook endpoints belong to one mode too.

`X-Enterprise-Mode` is a dashboard header. You do not need it with a key. If you send it, it must be `sandbox` or `live` (else `400 INVALID_MODE`) and name the key's own mode (else `403 KEY_MODE_MISMATCH`). A Live key answers `403 LIVE_LOCKED` while the workspace's Live is locked, and a Live Platform call answers `403 KYB_REQUIRED` until KYB is verified.

Guides: [Testing in Sandbox](https://docs.rekberpay.com/guides/testing), [Run a deal in Sandbox, then in Live](https://docs.rekberpay.com/guides/run-a-deal-sandbox-to-live).

## Idempotency

Send `Idempotency-Key: <UUID v4>` on writes. The server stores the first successful answer and returns it again for a retry with the same key and body, with the header `Idempotent-Replay: true`, and does nothing else.

- **Required** on every Platform API write made with a key (`POST`, `PUT`, `PATCH`, `DELETE` under `/v1/enterprise/platform`). Without it: `400 IDEMPOTENCY_KEY_REQUIRED`.
- **Honoured** on the B2B writes: counterparty create, deals and milestones, activate, cancel, fund, deliver, dispute, approvals, release, payout instructions. There it is optional, but send it anyway.
- Not used on adding a webhook or rotating its secret, because those answers hold a secret.
- Kept for **24 hours**, scoped to the key, the workspace, the mode, the method and the exact path. Only `2xx` answers are stored, so a refused call can be retried with the same key.
- The key must be a real version 4 UUID (`crypto.randomUUID()`, `uuid.uuid4()`). Anything else: `400 IDEMPOTENCY_KEY_INVALID`.
- Same key, different JSON body: `422 IDEMPOTENCY_KEY_CONFLICT`.
- Retry while the first call still runs: `409 IDEMPOTENCY_KEY_IN_FLIGHT`. Wait and retry with the same key.
- Multipart uploads (KYC, dispute evidence) bind the key to the path, not the files. Use a new key for every upload.

| Answer | What to do |
|--------|------------|
| Timeout, connection error, `5xx` | Retry with the same key, with backoff |
| `409 IDEMPOTENCY_KEY_IN_FLIGHT`, `409 CONCURRENT_MODIFICATION` | Wait a moment, retry with the same key |
| Other `409` (`INVALID_STATE`, `NOT_DRAFT`, ...) | Read the resource and decide. Do not retry blindly |
| `429 RATE_LIMITED` | Wait `Retry-After` seconds, retry with the same key |
| Other `4xx` | Fix the request. A new body needs a new key |

Guide: [Idempotency and retries](https://docs.rekberpay.com/guides/idempotency).

## Errors

Every error has the same envelope. Branch on `error.code`, never on `message` (messages can change, and some are in Indonesian).

```json
{
    "success": false,
    "error": {
        "code": "INVALID_BODY",
        "message": "Invalid request.",
        "details": {
            "formErrors": [],
            "fieldErrors": {
                "title": ["Too small: expected string to have >=2 characters"]
            }
        }
    }
}
```

Validation errors add `error.details.fieldErrors`. Some errors add their own fields, for example `existing` on `DUPLICATE_COUNTERPARTY` or `limits` on `INVALID_AMOUNT`.

| Status | Codes you will see | Retry? |
|--------|--------------------|--------|
| `400` | `INVALID_BODY`, `INVALID_QUERY`, `INVALID_MODE`, `IDEMPOTENCY_KEY_REQUIRED`, `IDEMPOTENCY_KEY_INVALID` | No, fix the request |
| `401` | `UNAUTHORIZED`, `INVALID_TOKEN`, `KEY_IP_NOT_ALLOWED`, `WORKSPACE_KEY_ONLY` | No, fix the key or the calling IP |
| `403` | `FORBIDDEN`, `SCOPE_REQUIRED`, `KEY_NOT_ALLOWED`, `KEY_IN_BROWSER`, `KEY_MODE_MISMATCH`, `LIVE_LOCKED`, `KYB_REQUIRED`, `IP_ALLOWLIST_REQUIRED`, `SUSPENDED` | No |
| `404` | `NOT_FOUND` (also for anything outside your workspace or mode) | No |
| `409` | `INVALID_STATE`, `CONCURRENT_MODIFICATION`, `IDEMPOTENCY_KEY_IN_FLIGHT` and state codes per endpoint | Read again, then decide |
| `422` | `IDEMPOTENCY_KEY_CONFLICT`, `LIMIT_EXCEEDED`, `NAME_MISMATCH` and others | No |
| `423` | `PLATFORM_FROZEN` (RekberPay paused your Platform access) | Contact RekberPay |
| `429` | `RATE_LIMITED`, plus `MAIL_LIMIT_REACHED` and others with `Retry-After` | Yes, after `Retry-After` |
| `5xx` | `INTERNAL_ERROR` and a few named ones. Quote `requestId` (in the error body) to support | Yes, same `Idempotency-Key`, with backoff |

On the Platform API, data of another partner, of the other mode, or of a user who has not linked to you answers `404 NOT_FOUND`, never `403`.

Reference: [Errors](https://docs.rekberpay.com/reference/errors), guide: [Errors and rate limits](https://docs.rekberpay.com/guides/errors-and-rate-limits).

Send `Content-Type: application/json` only when the request has a JSON body. A
`DELETE` or `POST` with that header and an empty body is refused before your key
is even checked, with `400 FST_ERR_CTP_EMPTY_JSON_BODY`. The samples in this repo
already do this.

## Rate limits

Every call counts against a shared budget of **300 requests a minute per user**. A workspace key counts against the member who created it, so all keys of one member share those 300. A call with no valid credential counts against a stricter budget per IP. Many routes add their own budget on top:

| Routes | Budget |
|--------|--------|
| Platform reads | 120 a minute per key |
| Platform deal and milestone writes (create, cancel, checkout, ship, extend, dispute, evidence) | 60 a minute per key |
| Platform user writes (create, update, unlink, claim link, deletion, KYC submit and simulate) | 30 a minute per key |
| Platform money (confirm, decide a dispute, add bank account, withdraw, the two sandbox time shortcuts) | 30 a minute per key |
| Sandbox checkout simulate (`/v1/platform/checkout/:token/simulate`) | 20 a minute per IP |
| B2B fund (sandbox), deliver, dispute, decide, release, cancel, payout instruction writes | 30 a minute per member |
| B2B `POST .../pay` (live payment) | 10 a minute per member |
| Webhook list and delivery log | 60 a minute per member |

Answers carry `x-ratelimit-limit`, `x-ratelimit-remaining` and `x-ratelimit-reset`. Over budget you get `429 RATE_LIMITED` with `Retry-After` in seconds. For high volume, make keys from different members. Poll the event feed every 15 to 60 seconds, not faster.

## Webhooks

An admin adds webhook endpoints in the dashboard (Developers, Webhooks). A key can list them and read the delivery log ([events.md](docs/b2b-escrow/events.md)) but cannot add, change or delete them. Each endpoint belongs to one mode and receives only that mode's events. Up to 10 endpoints per mode. The URL must be public `https` (port 443, 8443 or another public port), at most 500 characters, with no credentials, and redirects are not followed.

The signing secret starts with `whsec_` and is shown once. Rotating it stops the old secret at once.

### Events

Choose events by name, or `*` for all. Answer `2xx` to events you do not know.

| Group | Events |
|-------|--------|
| Deals | `deal.created`, `deal.updated`, `deal.activated`, `deal.cancelled`, `deal.funded`, `deal.fee_proposed`, `deal.fee_agreed` |
| Milestones (B2B) | `milestone.added`, `milestone.updated`, `milestone.funded`, `milestone.evidence_submitted`, `milestone.revision_requested`, `milestone.approved`, `milestone.released` |
| Milestones (Platform) | `milestone.paid`, `milestone.shipped`, `milestone.delivered`, `milestone.received`, `milestone.release_pending`, `milestone.released`, `milestone.auto_released`, `milestone.auto_refunded`, `milestone.release_reversed`, `milestone.extended` |
| Approvals | `approval.requested`, `approval.decided` |
| Disputes | `dispute.opened`, `dispute.evidence_added`, `dispute.resolved` |
| Payouts | `disbursement.queued`, `disbursement.requeued`, `disbursement.processing`, `disbursement.settled`, `disbursement.failed`, `payout_instruction.created`, `payout_instruction.updated`, `payout_instruction.deleted`, `payout_instruction.verified`, `payout_instruction.suspended` |
| Refunds | `refund.queued`, `refund.requeued`, `refund.processing`, `refund.settled`, `refund.failed` |
| Counterparties | `counterparty.created`, `counterparty.updated`, `counterparty.kyb_updated`, `counterparty.link_requested`, `counterparty.linked`, `counterparty.link_declined`, `counterparty.unlinked` |
| Documents | `document.added`, `document.deleted` |
| Platform users and money | `platform.user.linked`, `platform.user.consent_declined`, `platform.user.claimed`, `platform.user.unlinked`, `platform.user.kyc_updated`, `platform.user.balance_scope_changed`, `platform.user.deletion_requested`, `platform.user.deletion_cancelled`, `platform.user.deleted`, `bank_account.added`, `withdrawal.requested`, `withdrawal.settled`, `withdrawal.failed`, `withdrawal.returned`, `deposit.required`, `deposit.paid`, `deposit.applied`, `deposit.returned` |
| Ratings and chat | `rating.created`, `rating.published`, `rating.hidden`, `message.created` |
| Workspace | `account.created`, `account.updated`, `settings.updated`, `member.added`, `member.invited`, `member.joined`, `member.removed`, `member.role_changed`, `webhook.paused` |

The full list with every payload: [Webhooks reference](https://docs.rekberpay.com/reference/webhooks) and [Platform webhook events](https://docs.rekberpay.com/reference/enterprise-platform#webhook-events). Platform payloads are summarised in [docs/platform/webhooks.md](docs/platform/webhooks.md).

### Delivery

Each delivery is a `POST` with a one-line compact JSON body and these headers:

| Header | Value |
|--------|-------|
| `Content-Type` | `application/json` |
| `User-Agent` | `RekberPay-Webhooks/1.0` |
| `X-RekberPay-Event` | The event name, for example `milestone.released` |
| `X-RekberPay-Delivery` | The ID of this delivery. A retry has its own |
| `X-RekberPay-Signature` | `t=<unix seconds>,v1=<hex>` |

Payload:

```json
{
    "id": "11111118-1111-4111-8111-111111111111",
    "seq": 140544,
    "event": "milestone.released",
    "account_id": "fffffff2-ffff-4fff-8fff-ffffffffffff",
    "entity_type": "milestone",
    "entity_id": "fffffff4-ffff-4fff-8fff-ffffffffffff",
    "deal_id": "eeeeeee4-eeee-4eee-8eee-eeeeeeeeeeee",
    "amount": 30000000,
    "summary": "Released DEAL-2026-0009 / Tooling and proof approval in 2 payouts",
    "occurred_at": "2026-10-13T14:33:16.481Z",
    "livemode": false,
    "data": { "previous": null, "next": { "status": "released" } }
}
```

- `id` is the event ID. It stays the same on every retry and resend: deduplicate on it. (`webhook.test` is the one exception: its `id` is the delivery ID.)
- `seq` is the same increasing number as the event feed. Deliveries can arrive out of order, so ignore an event whose `seq` is lower than the last one you applied for that entity, or read the current state first.
- `livemode` is `false` for Sandbox events. Never act on `livemode: false` in production.

### Verify the signature

The server computes `v1 = hex(HMAC-SHA256(secret, "<t>.<raw body>"))` and sends `X-RekberPay-Signature: t=<t>,v1=<v1>`. To verify:

1. Split the header on `,`. Take `t` (digits) and every `v1` (64 lowercase hex characters). Accept any `v1` that matches, so a future dual signature during rotation keeps working.
2. Refuse if `t` is more than 300 seconds from your clock (replay protection; keep NTP on).
3. Compute the HMAC over the **raw bytes** you received, `t`, a dot, then the body. Parsing and re-serialising the JSON changes the bytes and breaks the check.
4. Compare in constant time (`timingSafeEqual`, `hmac.compare_digest`).

Ready-made helpers with a self-check: [Node.js](examples/node/verify-webhook.js), [Python](examples/python/verify_webhook.py). They are checked against a real delivery signed by RekberPay's signer, published in the [webhook guide](https://docs.rekberpay.com/guides/handling-webhooks#verify).

### Retries

- Answer `2xx` within **10 seconds**, or the attempt fails. Store the event, answer, then work in the background.
- A failed attempt is retried after 10 s, 20 s, 30 s, 45 s and 60 s, then 2 min, 2 min, 2.5 min, 3 min and 3 min, then every hour until 24 hours after the first attempt (34 attempts at most), each with about 10% jitter. Then the delivery is `failed`. You can still send it again from the dashboard.
- An endpoint is paused after 20 failed attempts in a row whose streak began at least 1 hour earlier. A `webhook.paused` event goes to your other endpoints. Fix it, resume it in the dashboard, then backfill from the event feed.

Guide: [Receiving webhooks](https://docs.rekberpay.com/guides/handling-webhooks).

## Polling events

The event feed is the fallback and the backfill for webhooks. It needs only `read`, works with any key and has the same `id` and `seq` as webhook payloads.

```bash
curl "https://api.rekberpay.com/v1/enterprise/events?after=140563&limit=50" \
  -H "Authorization: Bearer rpe_test_xxx"
```

Store `next_after` and send it as `after` on the next poll. If a page comes back full, poll again at once. `seq` has gaps: never wait for a missing number. Keep one stored `seq` per mode. Details: [docs/b2b-escrow/events.md](docs/b2b-escrow/events.md), guide: [Polling events](https://docs.rekberpay.com/guides/polling-events).

## Endpoint index

All paths are under `https://api.rekberpay.com/v1`.

### B2B escrow

| Method | Path | Role (key creator) | Page |
|--------|------|--------------------|------|
| `GET` | `/enterprise/counterparties` | any | [counterparties](docs/b2b-escrow/counterparties.md#list-counterparties) |
| `POST` | `/enterprise/counterparties` | `operator` | [counterparties](docs/b2b-escrow/counterparties.md#add-a-counterparty) |
| `PATCH` | `/enterprise/counterparties/:id` | `operator` | [counterparties](docs/b2b-escrow/counterparties.md#update-a-counterparty) |
| `GET` | `/enterprise/payout-instructions` | any | [counterparties](docs/b2b-escrow/counterparties.md#list-payout-instructions) |
| `GET` | `/enterprise/payout-instructions/:id` | any | [counterparties](docs/b2b-escrow/counterparties.md#get-a-payout-instruction) |
| `POST` | `/enterprise/payout-instructions` | `finance` | [counterparties](docs/b2b-escrow/counterparties.md#add-a-payout-instruction) |
| `GET` | `/enterprise/deals` | any | [deals](docs/b2b-escrow/deals-and-milestones.md#list-deals) |
| `GET` | `/enterprise/deals/:id` | any | [deals](docs/b2b-escrow/deals-and-milestones.md#get-a-deal) |
| `POST` | `/enterprise/deals` | `operator` | [deals](docs/b2b-escrow/deals-and-milestones.md#create-a-deal) |
| `POST` | `/enterprise/deals/:id/milestones` | `operator` | [deals](docs/b2b-escrow/deals-and-milestones.md#add-a-milestone) |
| `POST` | `/enterprise/deals/:id/activate` | `operator` | [deals](docs/b2b-escrow/deals-and-milestones.md#activate-a-deal) |
| `POST` | `/enterprise/deals/:id/cancel` | `operator` (`finance` with money held) | [deals](docs/b2b-escrow/deals-and-milestones.md#cancel-a-deal) |
| `POST` | `/enterprise/deals/:id/fund` | `finance`, Sandbox | [funding](docs/b2b-escrow/funding-and-release.md#fund-the-whole-deal-sandbox) |
| `POST` | `/enterprise/deals/:id/milestones/:mid/fund` | `finance`, Sandbox | [funding](docs/b2b-escrow/funding-and-release.md#fund-one-milestone-sandbox) |
| `POST` | `/enterprise/deals/:id/milestones/:mid/submit-evidence` | `operator` | [funding](docs/b2b-escrow/funding-and-release.md#deliver-a-milestone) |
| `GET` | `/enterprise/approvals` | any | [funding](docs/b2b-escrow/funding-and-release.md#list-the-approval-queue) |
| `GET` | `/enterprise/approvals/:milestoneId` | any | [funding](docs/b2b-escrow/funding-and-release.md#get-an-approval) |
| `POST` | `/enterprise/approvals/:milestoneId/decide` | `finance` | [funding](docs/b2b-escrow/funding-and-release.md#decide-on-a-delivery) |
| `POST` | `/enterprise/deals/:id/milestones/:mid/release` | `finance` | [funding](docs/b2b-escrow/funding-and-release.md#release-a-milestone) |
| `POST` | `/enterprise/deals/:id/milestones/:mid/dispute` | `operator` | [funding](docs/b2b-escrow/funding-and-release.md#dispute-a-milestone) |
| `GET` | `/enterprise/payouts` | any | [funding](docs/b2b-escrow/funding-and-release.md#list-payouts) |
| `GET` | `/enterprise/events` | any | [events](docs/b2b-escrow/events.md#read-the-event-feed) |
| `GET` | `/enterprise/webhooks` | any | [events](docs/b2b-escrow/events.md#list-webhooks) |
| `GET` | `/enterprise/webhooks/:id/deliveries` | any | [events](docs/b2b-escrow/events.md#list-deliveries) |

Live funding (`POST .../pay`), shared deals, linked workspaces, fee agreements, the deal room, documents, notes, templates and reports are in the full docs: [Enterprise deals](https://docs.rekberpay.com/reference/enterprise-deals), [Fund a live milestone](https://docs.rekberpay.com/guides/fund-a-live-milestone).

### Platform API

Paths are under `/enterprise/platform`. Every write needs `write` on the key and an `Idempotency-Key`.

| Method | Path | Scope | Page |
|--------|------|-------|------|
| `GET` | `/settings` | none | [settings](docs/platform/settings.md) |
| `POST` | `/users` | `users` | [users](docs/platform/users.md#create-or-link-a-user) |
| `GET` | `/users/:ref` | `users` | [users](docs/platform/users.md#get-a-user) |
| `PATCH` | `/users/:ref` | `users` | [users](docs/platform/users.md#update-a-user) |
| `DELETE` | `/users/:ref` | `users` | [users](docs/platform/users.md#unlink-a-user) |
| `POST` | `/users/:ref/claim-link` | `users` | [users](docs/platform/users.md#create-a-claim-link) |
| `POST` | `/users/:ref/kyc` | `kyc` | [kyc](docs/platform/kyc.md#submit-kyc) |
| `GET` | `/users/:ref/kyc` | `kyc` | [kyc](docs/platform/kyc.md#get-kyc-status) |
| `POST` | `/users/:ref/kyc/simulate` | `kyc`, Sandbox | [kyc](docs/platform/kyc.md#simulate-a-kyc-result-sandbox) |
| `POST` | `/deals` | `orders` | [orders](docs/platform/orders-and-checkout.md#create-an-order) |
| `GET` | `/deals/:id` | `orders` | [orders](docs/platform/orders-and-checkout.md#get-an-order) |
| `GET` | `/deals` | `orders` | [orders](docs/platform/orders-and-checkout.md#list-orders) |
| `POST` | `/deals/:id/cancel` | `orders` | [orders](docs/platform/orders-and-checkout.md#cancel-an-order) |
| `POST` | `/deals/:id/milestones/:mid/cancel` | `orders` | [orders](docs/platform/orders-and-checkout.md#cancel-a-milestone) |
| `POST` | `/deals/:id/milestones/:mid/checkout` | `orders` | [orders](docs/platform/orders-and-checkout.md#get-a-checkout-link) |
| `POST` | `/v1/platform/checkout/:token/simulate` | none, Sandbox | [orders](docs/platform/orders-and-checkout.md#simulate-a-payment-sandbox) |
| `POST` | `/deals/:id/milestones/:mid/ship` | `orders` | [shipping](docs/platform/shipping-and-release.md#ship-a-milestone) |
| `POST` | `/deals/:id/milestones/:mid/confirm` | `orders:confirm` | [shipping](docs/platform/shipping-and-release.md#confirm-receipt) |
| `POST` | `/deals/:id/milestones/:mid/extend` | `orders` | [shipping](docs/platform/shipping-and-release.md#extend-the-automatic-release) |
| `POST` | `/deals/:id/milestones/:mid/simulate/advance-time` | `orders`, Sandbox | [shipping](docs/platform/shipping-and-release.md#advance-a-milestone-timer-sandbox) |
| `POST` | `/deals/:id/milestones/:mid/dispute` | `orders` | [disputes](docs/platform/disputes.md#open-a-dispute) |
| `POST` | `/deals/:id/milestones/:mid/dispute/evidence` | `orders` | [disputes](docs/platform/disputes.md#add-dispute-evidence) |
| `GET` | `/users/:ref/balance` | `balance:read` | [balances](docs/platform/balances-and-withdrawals.md#read-a-balance) |
| `GET` | `/users/:ref/bank-accounts` | `withdraw` | [balances](docs/platform/balances-and-withdrawals.md#list-bank-accounts) |
| `POST` | `/users/:ref/bank-accounts` | `withdraw` | [balances](docs/platform/balances-and-withdrawals.md#add-a-bank-account) |
| `POST` | `/users/:ref/bank-accounts/:id/simulate/skip-cooling-off` | `withdraw`, Sandbox | [balances](docs/platform/balances-and-withdrawals.md#skip-the-cooling-off-sandbox) |
| `POST` | `/users/:ref/withdrawals` | `withdraw` | [balances](docs/platform/balances-and-withdrawals.md#request-a-withdrawal) |
| `GET` | `/users/:ref/withdrawals/:id` | `withdraw` | [balances](docs/platform/balances-and-withdrawals.md#get-a-withdrawal) |

Account deletion, ratings and reputation, the deal chat and attachments, invoices and parcel tracking are documented in the [Platform API reference](https://docs.rekberpay.com/reference/enterprise-platform).

## Examples and Postman

- [examples/node](examples/node): Node.js 18 or later, no dependencies. Platform order flow, a short B2B flow and the webhook verifier.
- [examples/python](examples/python): Python 3.8 or later, standard library only. The same three scripts.
- [postman/rekberpay-enterprise.postman_collection.json](postman/rekberpay-enterprise.postman_collection.json): import it, set `apiKey` to your `rpe_test_` key.

Every example runs in **dry-run mode** when no key is set: it prints each request and makes no network call. Start there, then set `REKBERPAY_API_KEY` to a Sandbox key (`REKBERPAY_API_BASE` overrides the base URL). The flows refuse a key that is not `rpe_test_`.

## About the money

Funds are held by RekberPay's payment partner, not by RekberPay. RekberPay runs the escrow rules and forwards the release, refund and payout instructions to the partner. In Sandbox all money is test money.

## License

The examples and docs in this repo are released under the [MIT License](LICENSE).
