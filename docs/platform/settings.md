# Platform settings

Base path: `https://api.rekberpay.com/v1/enterprise/platform`. Rules that apply to every Platform call (auth, scopes, idempotency, errors) are in the [main README](../../README.md).

Common errors on every Platform route, in the order they are checked:

- `403 KEY_IN_BROWSER`, `401 KEY_IP_NOT_ALLOWED`, `401 INVALID_TOKEN`, `403 SUSPENDED` (the key creator's account is suspended), `403 SCOPE_REQUIRED` (a read-only key on a write).
- `400 INVALID_MODE`, `403 LIVE_LOCKED`, `403 KEY_MODE_MISMATCH` (the mode checks in the README).
- `403 KYB_REQUIRED` (Live without verified KYB), `404 NOT_FOUND` (Platform switched off in this mode), `423 PLATFORM_FROZEN`, `403 IP_ALLOWLIST_REQUIRED` (a Live key with a Platform scope and no approved IP list).
- On writes: `400 IDEMPOTENCY_KEY_REQUIRED`, `400 IDEMPOTENCY_KEY_INVALID`, `409 IDEMPOTENCY_KEY_IN_FLIGHT`, `422 IDEMPOTENCY_KEY_CONFLICT`.
- Per route: `403 SCOPE_REQUIRED` (the key or your terms lack the route's scope), `403 FORBIDDEN` (the key creator's role no longer allows it), `429 RATE_LIMITED`.
- In the handler: `404 NOT_FOUND` for anything outside your workspace or mode, `409 CONCURRENT_MODIFICATION` (two writes raced; nothing changed, send it again).

A personal API key or app session is refused on every Platform route with `403 KEY_NOT_ALLOWED`: only a workspace key or the dashboard may call them.

## Get your Platform settings

`GET /v1/enterprise/platform/settings`

Your Platform terms: the fee, who pays it by default, the daily cap, the confirm wait and the scopes your keys may hold. Run it first. `enabled: true` and `frozen: false` mean you can go on.

- **Scope:** none. Any workspace key of the workspace can call it, a read-only key too.
- **Rate limit:** 120 a minute per key.

```bash
curl "https://api.rekberpay.com/v1/enterprise/platform/settings" \
  -H "Authorization: Bearer rpe_test_xxx"
```

`200 OK` (trimmed)

```json
{
    "success": true,
    "data": {
        "enabled": true,
        "frozen": false,
        "fee_rate_bps": 200,
        "fee_min_idr": 2500,
        "default_fee_bearer": "buyer",
        "default_split_buyer_pct": 50,
        "daily_cap_idr": 50000000,
        "confirm_delay_minutes": 0,
        "confirm_delay_hours": 0,
        "allowed_scopes": ["users", "kyc", "orders", "balance:read", "withdraw", "ratings", "messages"],
        "deal_link_balance_payment": true,
        "partner_resolves_disputes": false,
        "invoice_branding": {
            "display_name": "Mitra Contoh",
            "name": "Mitra Contoh",
            "logo_url": null,
            "note": null,
            "footer_text": null
        }
    }
}
```

| Field | Meaning |
|-------|---------|
| `enabled`, `frozen` | The key's mode only. Sandbox and Live each have their own switch and freeze |
| `fee_rate_bps`, `fee_min_idr` | The RekberPay fee per order, in basis points (200 is 2%), and its minimum in rupiah. The default is 2% with a Rp2.500 minimum, but RekberPay can change your terms, so read them here instead of hard-coding them. The fee on each order is fixed when the order is created |
| `default_fee_bearer`, `default_split_buyer_pct` | Who pays the fee when an order does not say: `buyer`, `seller` or `split` |
| `daily_cap_idr` | The most your new orders may total per WIB day in this mode, cancelled orders left out. `null` (the default) means no cap |
| `confirm_delay_minutes` | `0`: your confirm releases at once. Otherwise the wait (10 minutes to 72 hours) before your confirm releases |
| `confirm_delay_hours` | The same wait rounded up to whole hours. Kept for older integrations; read `confirm_delay_minutes` |
| `allowed_scopes` | The Platform scopes your keys may hold. By default every scope but `orders:confirm`, which RekberPay must allow first |
| `deal_link_balance_payment` | Whether buyers may pay a deal link from their RekberPay balance. On by default |
| `partner_resolves_disputes` | Whether you may decide your own disputes ([Decide a dispute](disputes.md#decide-a-dispute-when-rekberpay-allows-it)). Off by default; only RekberPay switches it on |
| `show_unclaimed_profiles` and its `show_unclaimed_*` fields | Whether accounts you created and nobody claimed yet show a public profile. Set in the dashboard only |
| `invoice_branding` | The name, logo, note and footer shown on Platform invoices, the same in both modes. Set in the dashboard only. `null` if it could not be read |

| Status | Code | Cause |
|--------|------|-------|
| `404` | `NOT_FOUND` | Platform is switched off for this mode |
| `423` | `PLATFORM_FROZEN` | RekberPay paused your Platform access. The message says whom to contact |

Reference: [Get your Platform settings](https://docs.rekberpay.com/reference/enterprise-platform#get-your-platform-settings).
