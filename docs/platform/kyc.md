# Platform KYC

Base path: `https://api.rekberpay.com/v1/enterprise/platform`. Every write needs `write` on the key and an `Idempotency-Key`. The errors every Platform route can answer are listed in [settings.md](settings.md).

A person without verified KYC has limits per order, per 24 hours and in total, and cannot withdraw (`403 KYC_REQUIRED`). You can submit the identity check of an account you created that nobody claimed yet, while its KYC is `none` or `rejected`. In Live RekberPay's team reviews it. In Sandbox nothing is reviewed and no photo is stored: the KYC stays `pending` until you [simulate a result](#simulate-a-kyc-result-sandbox). Guide: [KYC through the API](https://docs.rekberpay.com/guides/platform-kyc).

## Submit KYC

`POST /v1/enterprise/platform/users/:ref/kyc` as `multipart/form-data`

- **Scope:** `kyc`
- **Rate limit:** 30 a minute per key
- **Idempotency:** required. The key is bound to the path, not to the form: a reused key replays the first answer and the new form is not processed. Use a new key for every upload.

| Part | Type | Required | Description |
|------|------|----------|-------------|
| `kyc_id_type` | text | Yes | `ktp`, `sim` or `passport` |
| `kyc_full_name_ktp` | text | Yes | The name on the ID, up to 120 characters. Must match a locked name |
| `kyc_nik` | text | Yes | The 16 digit NIK. In Sandbox a test NIK that ends in `0000`, for example `3171014501900000` |
| `kyc_entity_name` | text | No | A foundation or company name, up to 180 characters |
| `kyc_whatsapp` | text | Yes | Indonesian mobile number: `08`, `628` or `+628` followed by 8 to 12 digits, no spaces |
| `kyc_province` | text | Yes | One of the 38 province names, for example `DKI Jakarta` |
| `kyc_city`, `kyc_district`, `kyc_subdistrict` | text | Yes | Up to 120 characters each |
| `kyc_street_address` | text | Yes | Up to 500 characters |
| `kyc_bank_name` | text | Yes | A bank or e-wallet code such as `bca`, `mandiri`, `bri` or `gopay` |
| `kyc_account_number` | text | Yes | 4 to 40 digits |
| `front` | file | Yes | The ID card. JPG, PNG or WebP, up to 10 MB |
| `selfie` | file | Yes | The person holding the ID. JPG, PNG or WebP, up to 10 MB |

Send only these parts, each once. An unknown or repeated part answers `400 INVALID_BODY`. Each text part may be at most 1,024 bytes. The file type is read from the file's bytes, not its name, in Sandbox too.

```bash
curl -X POST "https://api.rekberpay.com/v1/enterprise/platform/users/seller-2001/kyc" \
  -H "Authorization: Bearer rpe_test_xxx" \
  -H "Idempotency-Key: 3d4e5f60-7182-4d9e-8fa0-1b2c3d4e5f60" \
  -F "kyc_id_type=ktp" \
  -F "kyc_full_name_ktp=Budi Santoso" \
  -F "kyc_nik=3171014501900000" \
  -F "kyc_whatsapp=081234567890" \
  -F "kyc_province=DKI Jakarta" \
  -F "kyc_city=Jakarta Selatan" \
  -F "kyc_district=Kebayoran Baru" \
  -F "kyc_subdistrict=Senayan" \
  -F "kyc_street_address=Jl. Asia Afrika No. 8" \
  -F "kyc_bank_name=bca" \
  -F "kyc_account_number=1234567890" \
  -F "front=@test-ktp.jpg" \
  -F "selfie=@test-selfie.jpg"
```

`202 Accepted`

```json
{
    "success": true,
    "data": {
        "partner_user_ref": "seller-2001",
        "kyc_status": "pending"
    }
}
```

| Status | Code | Cause |
|--------|------|-------|
| `400` | `INVALID_BODY` | Not multipart, a photo is missing, or a field is not valid. `details.fields` names the fields |
| `400` | `INVALID_NIK` | `kyc_nik` is not a valid NIK |
| `400` | `TYPE_NOT_ALLOWED`, `TYPE_MISMATCH`, `IMAGE_DECODE_FAILED`, `IMAGE_TOO_LARGE`, `FILE_EMPTY`, `POLYGLOT` | A photo was refused |
| `403` | `IDENTITY_BLOCKED` | RekberPay cannot accept this identity. Nothing is submitted |
| `404` | `NOT_FOUND` | No active link with this ref |
| `409` | `USER_MANAGED_BY_OWNER` | The person claimed the account, or it was theirs before they linked |
| `409` | `KYC_LOCKED` | A KYC is already pending or verified |
| `409` | `NIK_IN_USE` | This NIK already verifies another account |
| `413` | `FILE_TOO_LARGE` | A photo is over 10 MB |
| `422` | `NAME_MISMATCH` | The name is locked and does not match |
| `422` | `SANDBOX_TEST_NIK_REQUIRED` | A Sandbox KYC must use a NIK that ends in `0000` |
| `422` | `USER_NOT_AVAILABLE` | The account is suspended or closing |
| `429` | `KYC_SUBMIT_LIMITED`, `QUOTA_EXCEEDED` | Too many submissions or uploads. Try again tomorrow |
| `500`, `503` | `STORAGE_FAILED` | Nothing was submitted. Retry with a new `Idempotency-Key` |

You get `platform.user.kyc_updated` twice: now, with `kyc_status: "pending"`, and again when the review (or, in Sandbox, your simulation) ends.

## Get KYC status

`GET /v1/enterprise/platform/users/:ref/kyc`

Never returns the NIK, the name, the address, the bank or the photos.

- **Scope:** `kyc`
- **Rate limit:** 120 a minute per key

```bash
curl "https://api.rekberpay.com/v1/enterprise/platform/users/seller-2001/kyc" \
  -H "Authorization: Bearer rpe_test_xxx"
```

`200 OK`

```json
{
    "success": true,
    "data": {
        "kyc_status": "verified",
        "submitted_at": "2026-10-21T08:00:00.000Z",
        "reviewed_at": "2026-10-21T10:15:00.000Z",
        "rejection_reason": null
    }
}
```

`kyc_status` is `none`, `pending`, `verified` or `rejected`. `rejection_reason` is filled only for `rejected`, and only while the account is one you created that nobody claimed.

| Status | Code | Cause |
|--------|------|-------|
| `404` | `NOT_FOUND` | No active link with this ref |

## Simulate a KYC result (Sandbox)

`POST /v1/enterprise/platform/users/:ref/kyc/simulate`

Settles a pending Sandbox KYC at once and sends `platform.user.kyc_updated`. It only touches your test user, never a real RekberPay account. Answers `404` in Live.

- **Scope:** `kyc`
- **Rate limit:** 30 a minute per key

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `result` | string | Yes | `approved` or `rejected` |
| `reason` | string | No | 3 to 500 characters, without `<`, `>` or `"`. Shown as `rejection_reason` |

```bash
curl -X POST "https://api.rekberpay.com/v1/enterprise/platform/users/seller-2001/kyc/simulate" \
  -H "Authorization: Bearer rpe_test_xxx" \
  -H "Idempotency-Key: 4e5f6071-8293-4eaf-90b1-2c3d4e5f6071" \
  -H "Content-Type: application/json" \
  -d '{ "result": "approved" }'
```

`200 OK`

```json
{
    "success": true,
    "data": {
        "kyc_status": "verified",
        "submitted_at": "2026-10-21T07:55:00.000Z",
        "reviewed_at": "2026-10-21T07:56:00.000Z",
        "rejection_reason": null
    }
}
```

| Status | Code | Cause |
|--------|------|-------|
| `400` | `INVALID_BODY` | `result` is missing or not valid |
| `404` | `NOT_FOUND` | A Live request, or no active link with this ref |
| `409` | `KYC_NOT_PENDING` | There is no pending KYC to settle |
| `409` | `USER_MANAGED_BY_OWNER` | The account was not created by you in Sandbox, or it was claimed |
