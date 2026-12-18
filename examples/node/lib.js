// Tiny RekberPay Enterprise API client for the examples. Node 18+, no dependencies.
import { randomUUID } from 'node:crypto';

export const BASE = (process.env.REKBERPAY_API_BASE || 'https://api.rekberpay.com/v1').replace(/\/+$/, '');
const KEY = process.env.REKBERPAY_API_KEY || '';

// Dry-run when asked, or when no key is set: print each request, send nothing.
export const DRY_RUN = process.argv.includes('--dry-run') || !KEY;

if (!DRY_RUN && !KEY.startsWith('rpe_test_')) {
    // The flows use Sandbox shortcuts (simulate payment, skip timers). Never point them at Live.
    console.error('These examples run in Sandbox only. Set REKBERPAY_API_KEY to a rpe_test_ key.');
    process.exit(1);
}

export class ApiError extends Error {
    constructor(status, body) {
        super(`${status} ${body?.error?.code ?? 'ERROR'}: ${body?.error?.message ?? 'request failed'}`);
        this.status = status;
        this.code = body?.error?.code;
        this.body = body;
    }
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const RETRY_CODES = new Set(['IDEMPOTENCY_KEY_IN_FLIGHT', 'CONCURRENT_MODIFICATION']);

/**
 * Call the API and return `data`.
 * - Writes get a fresh Idempotency-Key, reused on every retry of this call.
 * - `form` sends a FormData body (multipart), `body` sends JSON.
 * - `auth: false` sends no key (the Sandbox checkout simulate takes the token in the path).
 * - In dry-run, prints the request and returns `fake` so the flow can go on.
 */
export async function api(method, path, { body, form, auth = true, fake = {} } = {}) {
    const url = path.startsWith('http') ? path : BASE + path;
    const headers = {};
    if (auth) headers.Authorization = `Bearer ${DRY_RUN ? 'rpe_test_xxx' : KEY}`;
    if (auth && method !== 'GET') headers['Idempotency-Key'] = randomUUID();
    let payload;
    if (form) payload = form;
    else if (body !== undefined) {
        headers['Content-Type'] = 'application/json';
        payload = JSON.stringify(body);
    }

    if (DRY_RUN) {
        console.log(`\n${method} ${url}`);
        for (const [k, v] of Object.entries(headers)) console.log(`  ${k}: ${v}`);
        if (form) console.log(`  multipart fields: ${[...form.keys()].join(', ')}`);
        else if (body !== undefined) console.log(`  ${JSON.stringify(body)}`);
        return fake;
    }

    for (let attempt = 0; ; attempt += 1) {
        let res;
        try {
            res = await fetch(url, { method, headers, body: payload });
        } catch (err) {
            if (attempt < 3) {
                await sleep(500 * 2 ** attempt);
                continue;
            }
            throw err;
        }
        const json = await res.json().catch(() => null);
        if (res.ok && json?.success) return json.data;
        const retryable =
            res.status === 429 || res.status >= 500 || (res.status === 409 && RETRY_CODES.has(json?.error?.code));
        if (retryable && attempt < 3) {
            const wait = Number(res.headers.get('retry-after')) * 1000 || 500 * 2 ** attempt;
            await sleep(wait);
            continue;
        }
        throw new ApiError(res.status, json);
    }
}

export function step(title) {
    console.log(`\n== ${title}`);
}
