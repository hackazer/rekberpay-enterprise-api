// Verify the X-RekberPay-Signature header of an enterprise webhook delivery.
// Run `node verify-webhook.js` for the self-check.
//
// Header: `t=<unix seconds>,v1=<hex>`, where v1 = HMAC-SHA256(secret, `${t}.${rawBody}`).
import { createHmac, timingSafeEqual } from 'node:crypto';
import { pathToFileURL } from 'node:url';

const TOLERANCE_SECONDS = 300;

/**
 * @param {string} secret   your endpoint's signing secret (whsec_...)
 * @param {string|undefined|null} header  the X-RekberPay-Signature value
 * @param {string|Buffer} rawBody  the body bytes exactly as received, before any JSON parsing
 * @param {{ toleranceSeconds?: number, nowSeconds?: number }} [opts]
 */
export function verifyRekberPaySignature(secret, header, rawBody, opts = {}) {
    if (typeof header !== 'string' || !secret) return false;
    let t = null;
    const signatures = [];
    for (const part of header.split(',')) {
        const [key, value] = part.trim().split('=', 2);
        if (key === 't' && /^\d{1,12}$/.test(value ?? '')) t = Number(value);
        else if (key === 'v1' && /^[0-9a-f]{64}$/.test(value ?? '')) signatures.push(value);
    }
    if (t === null || signatures.length === 0) return false;
    const now = opts.nowSeconds ?? Math.floor(Date.now() / 1000);
    if (Math.abs(now - t) > (opts.toleranceSeconds ?? TOLERANCE_SECONDS)) return false;
    const expected = createHmac('sha256', secret).update(`${t}.`).update(rawBody).digest();
    // Any matching v1 passes, so a dual signature during a secret rotation keeps working.
    return signatures.some((sig) => timingSafeEqual(expected, Buffer.from(sig, 'hex')));
}

// ---------------------------------------------------------------- self-check

// The sample delivery from the webhook guide
// (https://docs.rekberpay.com/guides/handling-webhooks#verify), signed with an obviously
// fake secret. Real secrets start with whsec_; never commit one.
const SAMPLE = {
    secret: 'whsec_example-0000-not-a-real-secret',
    t: 1792128796,
    header: 't=1792128796,v1=db00166409312b9e8f552cc1f3500f819a67b9c9975e01552028a23666340bd3',
    body: '{"id":"11111118-1111-4111-8111-111111111111","seq":140544,"event":"milestone.released","account_id":"fffffff2-ffff-4fff-8fff-ffffffffffff","entity_type":"milestone","entity_id":"fffffff4-ffff-4fff-8fff-ffffffffffff","deal_id":"eeeeeee4-eeee-4eee-8eee-eeeeeeeeeeee","amount":30000000,"summary":"Released DEAL-2026-0009 / Tooling and proof approval in 2 payouts","occurred_at":"2026-10-13T14:33:16.481Z","livemode":false,"data":{"previous":null,"next":{"status":"released"}}}',
};

// Signs with WebCrypto, a separate HMAC implementation from node:crypto's createHmac above.
async function signIndependently(secret, t, body) {
    const key = await crypto.subtle.importKey('raw', new TextEncoder().encode(secret), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
    const mac = await crypto.subtle.sign('HMAC', key, new TextEncoder().encode(`${t}.${body}`));
    return Buffer.from(mac).toString('hex');
}

async function selfCheck() {
    const results = [];
    const check = (name, ok) => {
        results.push(ok);
        console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}`);
    };
    const at = { nowSeconds: SAMPLE.t };

    const independent = await signIndependently(SAMPLE.secret, SAMPLE.t, SAMPLE.body);
    check('independent HMAC equals the published v1', `t=${SAMPLE.t},v1=${independent}` === SAMPLE.header);
    check('accepts the published delivery', verifyRekberPaySignature(SAMPLE.secret, SAMPLE.header, SAMPLE.body, at));
    check('accepts it as a Buffer', verifyRekberPaySignature(SAMPLE.secret, SAMPLE.header, Buffer.from(SAMPLE.body), at));
    check('rejects a tampered body', !verifyRekberPaySignature(SAMPLE.secret, SAMPLE.header, SAMPLE.body.replace('30000000', '30000001'), at));
    check('rejects a re-serialised body', !verifyRekberPaySignature(SAMPLE.secret, SAMPLE.header, JSON.stringify(JSON.parse(SAMPLE.body), null, 2), at));
    check('rejects the wrong secret', !verifyRekberPaySignature('whsec_wrong', SAMPLE.header, SAMPLE.body, at));
    check('rejects a timestamp outside 300 s', !verifyRekberPaySignature(SAMPLE.secret, SAMPLE.header, SAMPLE.body, { nowSeconds: SAMPLE.t + 301 }));
    check('rejects a missing header', !verifyRekberPaySignature(SAMPLE.secret, undefined, SAMPLE.body, at));
    check('rejects a header without v1', !verifyRekberPaySignature(SAMPLE.secret, `t=${SAMPLE.t}`, SAMPLE.body, at));

    const now = Math.floor(Date.now() / 1000);
    const fresh = '{"id":"22222222-2222-4222-8222-222222222222","event":"webhook.test","livemode":false}';
    const sig = await signIndependently(SAMPLE.secret, now, fresh);
    check('accepts a fresh delivery signed now', verifyRekberPaySignature(SAMPLE.secret, `t=${now},v1=${sig}`, fresh));
    check('accepts any matching v1 (rotation)', verifyRekberPaySignature(SAMPLE.secret, `t=${now},v1=${'0'.repeat(64)},v1=${sig}`, fresh));

    const failed = results.filter((ok) => !ok).length;
    console.log(failed ? `\n${failed} check(s) failed` : `\nAll ${results.length} checks passed`);
    process.exit(failed ? 1 : 0);
}

// argv[1] is unset under `node -e` and in a REPL: only run the self-check when started as a script.
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) selfCheck();
