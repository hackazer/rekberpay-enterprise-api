"""Verify the X-RekberPay-Signature header of an enterprise webhook delivery.

Run `python3 verify_webhook.py` for the self-check.

Header: `t=<unix seconds>,v1=<hex>`, where v1 = HMAC-SHA256(secret, f"{t}.{raw_body}").
"""
import hashlib
import hmac
import json
import re
import sys
import time

TOLERANCE_SECONDS = 300
_T = re.compile(r"^\d{1,12}$")
_V1 = re.compile(r"^[0-9a-f]{64}$")


def verify_rekberpay_signature(secret, header, raw_body, tolerance=TOLERANCE_SECONDS, now=None):
    """`raw_body` is the bytes exactly as received (in Flask: request.get_data()), before any JSON parsing."""
    if not header or not secret:
        return False
    if isinstance(raw_body, str):
        raw_body = raw_body.encode()
    timestamp = None
    signatures = []
    for part in header.split(","):
        key, _, value = part.strip().partition("=")
        if key == "t" and _T.match(value):
            timestamp = int(value)
        elif key == "v1" and _V1.match(value):
            signatures.append(value)
    if timestamp is None or not signatures:
        return False
    now = int(time.time()) if now is None else now
    if abs(now - timestamp) > tolerance:
        return False
    expected = hmac.new(secret.encode(), f"{timestamp}.".encode() + raw_body, hashlib.sha256).hexdigest()
    # Any matching v1 passes, so a dual signature during a secret rotation keeps working.
    return any(hmac.compare_digest(expected, sig) for sig in signatures)


# ---------------------------------------------------------------- self-check

# The sample delivery from the webhook guide
# (https://docs.rekberpay.com/guides/handling-webhooks#verify), signed with an obviously
# fake secret. Real secrets start with whsec_; never commit one.
SAMPLE_SECRET = "whsec_example-0000-not-a-real-secret"
SAMPLE_T = 1792128796
SAMPLE_HEADER = "t=1792128796,v1=db00166409312b9e8f552cc1f3500f819a67b9c9975e01552028a23666340bd3"
SAMPLE_BODY = (
    b'{"id":"11111118-1111-4111-8111-111111111111","seq":140544,"event":"milestone.released",'
    b'"account_id":"fffffff2-ffff-4fff-8fff-ffffffffffff","entity_type":"milestone",'
    b'"entity_id":"fffffff4-ffff-4fff-8fff-ffffffffffff","deal_id":"eeeeeee4-eeee-4eee-8eee-eeeeeeeeeeee",'
    b'"amount":30000000,"summary":"Released DEAL-2026-0009 / Tooling and proof approval in 2 payouts",'
    b'"occurred_at":"2026-10-13T14:33:16.481Z","livemode":false,"data":{"previous":null,"next":{"status":"released"}}}'
)


def _sign_independently(secret, t, body):
    """HMAC-SHA256 built by hand from RFC 2104 with hashlib only, not the hmac module."""
    key = secret.encode()
    if len(key) > 64:
        key = hashlib.sha256(key).digest()
    key = key.ljust(64, b"\0")
    inner = hashlib.sha256(bytes(b ^ 0x36 for b in key) + f"{t}.".encode() + body).digest()
    return hashlib.sha256(bytes(b ^ 0x5C for b in key) + inner).hexdigest()


def self_check():
    results = []

    def check(name, ok):
        results.append(ok)
        print(f"{'PASS' if ok else 'FAIL'}  {name}")

    at = {"now": SAMPLE_T}
    independent = _sign_independently(SAMPLE_SECRET, SAMPLE_T, SAMPLE_BODY)
    check("independent HMAC equals the published v1", f"t={SAMPLE_T},v1={independent}" == SAMPLE_HEADER)
    check("accepts the published delivery", verify_rekberpay_signature(SAMPLE_SECRET, SAMPLE_HEADER, SAMPLE_BODY, **at))
    check(
        "accepts it as a str",
        verify_rekberpay_signature(SAMPLE_SECRET, SAMPLE_HEADER, SAMPLE_BODY.decode(), **at),
    )
    check(
        "rejects a tampered body",
        not verify_rekberpay_signature(SAMPLE_SECRET, SAMPLE_HEADER, SAMPLE_BODY.replace(b"30000000", b"30000001"), **at),
    )
    reserialised = json.dumps(json.loads(SAMPLE_BODY), indent=2).encode()
    check("rejects a re-serialised body", not verify_rekberpay_signature(SAMPLE_SECRET, SAMPLE_HEADER, reserialised, **at))
    check("rejects the wrong secret", not verify_rekberpay_signature("whsec_wrong", SAMPLE_HEADER, SAMPLE_BODY, **at))
    check(
        "rejects a timestamp outside 300 s",
        not verify_rekberpay_signature(SAMPLE_SECRET, SAMPLE_HEADER, SAMPLE_BODY, now=SAMPLE_T + 301),
    )
    check("rejects a missing header", not verify_rekberpay_signature(SAMPLE_SECRET, None, SAMPLE_BODY, **at))
    check("rejects a header without v1", not verify_rekberpay_signature(SAMPLE_SECRET, f"t={SAMPLE_T}", SAMPLE_BODY, **at))

    now = int(time.time())
    fresh = b'{"id":"22222222-2222-4222-8222-222222222222","event":"webhook.test","livemode":false}'
    sig = _sign_independently(SAMPLE_SECRET, now, fresh)
    check("accepts a fresh delivery signed now", verify_rekberpay_signature(SAMPLE_SECRET, f"t={now},v1={sig}", fresh))
    check(
        "accepts any matching v1 (rotation)",
        verify_rekberpay_signature(SAMPLE_SECRET, f"t={now},v1={'0' * 64},v1={sig}", fresh),
    )

    failed = results.count(False)
    print(f"\n{failed} check(s) failed" if failed else f"\nAll {len(results)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(self_check())
