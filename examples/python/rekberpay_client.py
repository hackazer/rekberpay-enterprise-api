"""Tiny RekberPay Enterprise API client for the examples. Python 3.8+, standard library only."""
import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid

BASE = os.environ.get("REKBERPAY_API_BASE", "https://api.rekberpay.com/v1").rstrip("/")
_KEY = os.environ.get("REKBERPAY_API_KEY", "")

# Dry-run when asked, or when no key is set: print each request, send nothing.
DRY_RUN = "--dry-run" in sys.argv or not _KEY

if not DRY_RUN and not _KEY.startswith("rpe_test_"):
    # The flows use Sandbox shortcuts (simulate payment, skip timers). Never point them at Live.
    sys.exit("These examples run in Sandbox only. Set REKBERPAY_API_KEY to a rpe_test_ key.")

_RETRY_CODES = {"IDEMPOTENCY_KEY_IN_FLIGHT", "CONCURRENT_MODIFICATION"}


class ApiError(Exception):
    def __init__(self, status, body):
        err = (body or {}).get("error") or {}
        super().__init__(f"{status} {err.get('code', 'ERROR')}: {err.get('message', 'request failed')}")
        self.status = status
        self.code = err.get("code")
        self.body = body


def multipart(fields, files):
    """Encode text fields and (name, filename, content_type, bytes) files as multipart/form-data."""
    boundary = uuid.uuid4().hex
    out = bytearray()
    for name, value in fields.items():
        out += f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
    for name, filename, ctype, data in files:
        out += (
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="{filename}"\r\n'
            f"Content-Type: {ctype}\r\n\r\n"
        ).encode()
        out += data + b"\r\n"
    out += f"--{boundary}--\r\n".encode()
    return bytes(out), f"multipart/form-data; boundary={boundary}", list(fields) + [f[0] for f in files]


def api(method, path, body=None, form=None, auth=True, fake=None):
    """Call the API and return `data`.

    Writes get a fresh Idempotency-Key, reused on every retry of this call.
    `form` is the tuple from multipart(). `auth=False` sends no key.
    In dry-run, prints the request and returns `fake` so the flow can go on.
    """
    url = path if path.startswith("http") else BASE + path
    headers = {"Accept": "application/json"}
    if auth:
        headers["Authorization"] = "Bearer " + ("rpe_test_xxx" if DRY_RUN else _KEY)
        if method != "GET":
            headers["Idempotency-Key"] = str(uuid.uuid4())
    data = None
    if form is not None:
        data, headers["Content-Type"], names = form
    elif body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"

    if DRY_RUN:
        print(f"\n{method} {url}")
        for k, v in headers.items():
            if k != "Accept":
                print(f"  {k}: {v if form is None or k != 'Content-Type' else 'multipart/form-data'}")
        if form is not None:
            print("  multipart fields: " + ", ".join(names))
        elif body is not None:
            print("  " + json.dumps(body))
        return fake if fake is not None else {}

    attempt = 0
    while True:
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=30) as res:
                parsed = json.loads(res.read() or b"null")
                if parsed and parsed.get("success"):
                    return parsed["data"]
                raise ApiError(res.status, parsed)
        except urllib.error.HTTPError as e:
            try:
                parsed = json.loads(e.read() or b"null")
            except ValueError:
                parsed = None
            code = ((parsed or {}).get("error") or {}).get("code")
            retryable = e.code == 429 or e.code >= 500 or (e.code == 409 and code in _RETRY_CODES)
            if not retryable or attempt >= 3:
                raise ApiError(e.code, parsed) from None
            wait = e.headers.get("Retry-After")
            time.sleep(float(wait) if wait else 0.5 * 2 ** attempt)
        except urllib.error.URLError:
            if attempt >= 3:
                raise
            time.sleep(0.5 * 2 ** attempt)
        attempt += 1


def step(title):
    print(f"\n== {title}")
