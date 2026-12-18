"""One Platform API order in Sandbox: users, KYC, bank account, order, checkout,
simulated payment, ship, release, balance, withdrawal.

    python3 platform_flow.py --dry-run      print the requests only
    REKBERPAY_API_KEY=rpe_test_... python3 platform_flow.py
    ... python3 platform_flow.py --confirm  release with your own confirm (needs orders:confirm)

The key needs read, write, users, kyc, orders, balance:read and withdraw.
"""
import base64
import sys
import time

from rekberpay_client import DRY_RUN, ApiError, api, multipart, step

SELLER = "seller-2001"
BUYER = "buyer-1001"
FAKE_DEAL = "3e4f5a6b-7c8d-4e9f-a0b1-c2d3e4f5a6b7"
FAKE_MILESTONE = "4f5a6b7c-8d9e-4fa0-b1c2-d3e4f5a6b7c8"
FAKE_BANK = "5a6b7c8d-9e0f-4a1b-8c2d-3e4f5a6b7c8d"
FAKE_WITHDRAWAL = "6b7c8d9e-0f1a-4b2c-9d3e-4f5a6b7c8d9e"
# A 1x1 PNG: the Sandbox accepts any small real image for KYC.
PNG_1PX = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
)


def main():
    if DRY_RUN:
        print("Dry-run: no request is sent. Set REKBERPAY_API_KEY=rpe_test_... to run it for real.")

    step("1. Check the Platform terms")
    settings = api("GET", "/enterprise/platform/settings", fake={"enabled": True, "frozen": False})
    print(f"enabled={settings['enabled']} frozen={settings['frozen']}")

    step("2. Create the seller and the buyer")
    for ref, email, name in [
        (SELLER, "budi.seller@example.com", "Budi Santoso"),
        (BUYER, "sari.buyer@example.com", "Sari Wulandari"),
    ]:
        user = api(
            "POST",
            "/enterprise/platform/users",
            body={"partner_user_ref": ref, "email": email, "full_name": name},
            fake={"partner_user_ref": ref, "link_status": "active"},
        )
        print(f"{user['partner_user_ref']}: {user['link_status']}")
        if user["link_status"] != "active":
            # A ref you unlinked before (or an email that already has an account) waits for the person to accept.
            sys.exit(f"{ref} is {user['link_status']}. Open {user.get('connect_url') or 'its connect link'} to accept, or use a new ref and email.")

    step("3. Verify the seller (Sandbox KYC with a test NIK ending in 0000)")
    form = multipart(
        {
            "kyc_id_type": "ktp",
            "kyc_full_name_ktp": "Budi Santoso",
            "kyc_nik": "3171014501900000",
            "kyc_whatsapp": "081234567890",
            "kyc_province": "DKI Jakarta",
            "kyc_city": "Jakarta Selatan",
            "kyc_district": "Kebayoran Baru",
            "kyc_subdistrict": "Senayan",
            "kyc_street_address": "Jl. Asia Afrika No. 8",
            "kyc_bank_name": "bca",
            "kyc_account_number": "1234567890",
        },
        [("front", "front.png", "image/png", PNG_1PX), ("selfie", "selfie.png", "image/png", PNG_1PX)],
    )
    try:
        api("POST", f"/enterprise/platform/users/{SELLER}/kyc", form=form)
        kyc = api(
            "POST",
            f"/enterprise/platform/users/{SELLER}/kyc/simulate",
            body={"result": "approved"},
            fake={"kyc_status": "verified"},
        )
        print(f"KYC: {kyc['kyc_status']}")
    except ApiError as err:
        # A second run: the seller is already verified.
        if err.code != "KYC_LOCKED":
            raise
        print("KYC already pending or verified")

    step("4. Add the seller payout bank account (starts a 24 hour cooling-off)")
    try:
        bank = api(
            "POST",
            f"/enterprise/platform/users/{SELLER}/bank-accounts",
            body={"bank_code": "BCA", "account_number": "1234567890", "holder_name": "Budi Santoso"},
            fake={"id": FAKE_BANK, "usable": False},
        )
        bank_id = bank["id"]
    except ApiError as err:
        if err.code != "BANK_ACCOUNT_EXISTS":
            raise
        bank_id = err.body["error"]["bank_account_id"]
    print(f"bank account {bank_id}")

    step("5. Create the order")
    deal = api(
        "POST",
        "/enterprise/platform/deals",
        body={
            "buyer_ref": BUYER,
            "seller_ref": SELLER,
            "title": "Custom teak desk",
            "partner_order_ref": f"ORD-{int(time.time() * 1000)}",  # unique per workspace
            "milestones": [{"title": "Full payment", "amount": 1000000}],
        },
        fake={
            "id": FAKE_DEAL,
            "status": "awaiting_funding",
            "milestones": [{"id": FAKE_MILESTONE, "payout_amount": 1000000}],
        },
    )
    milestone = deal["milestones"][0]
    ms_path = f"/enterprise/platform/deals/{deal['id']}/milestones/{milestone['id']}"
    print(f"deal {deal['id']} {deal['status']}, seller gets {milestone['payout_amount']}")

    step("6. Get a checkout link and pay it with test money")
    checkout = api("POST", f"{ms_path}/checkout", fake={"url": "https://rekberpay.com/checkout/p/<checkout-token>"})
    print(f"send the buyer to {checkout['url']}")
    token = checkout["url"].split("/checkout/p/")[1]
    # No API key here: the checkout token is the credential.
    paid = api(
        "POST", f"/platform/checkout/{token}/simulate", auth=False, fake={"milestone_status": "paid", "is_test": True}
    )
    print(f"milestone {paid['milestone_status']}")

    step("7. Ship")
    shipped = api(
        "POST",
        f"{ms_path}/ship",
        body={"courier": "JNE", "tracking_number": f"JNE{int(time.time() * 1000)}"},
        fake={"status": "shipped"},
    )
    print(f"milestone {shipped['status']}, auto release at {shipped.get('auto_release_at') or '(dry-run)'}")

    step("8. Release")
    if "--confirm" in sys.argv:
        # Your own confirm for the buyer. Needs orders:confirm, which RekberPay must allow first.
        released = api("POST", f"{ms_path}/confirm", body={}, fake={"status": "released"})
        if released["status"] == "release_pending":
            # Your workspace has a confirm wait: the money moves at release_at. Sandbox shortcut: run it out now.
            print(f"milestone release_pending until {released['release_at']}")
            released = api("POST", f"{ms_path}/simulate/advance-time", body={})
    else:
        # Sandbox shortcut: run the automatic release clock out now.
        released = api("POST", f"{ms_path}/simulate/advance-time", body={}, fake={"status": "released"})
    print(f"milestone {released['status']}")

    step("9. Read the seller balance")
    balance = api("GET", f"/enterprise/platform/users/{SELLER}/balance", fake={"partner_balance": 1000000})
    print(f"partner_balance {balance['partner_balance']}")

    step("10. Pay the seller out")
    api(
        "POST",
        f"/enterprise/platform/users/{SELLER}/bank-accounts/{bank_id}/simulate/skip-cooling-off",
        body={},
        fake={"id": bank_id, "usable": True},
    )
    withdrawal = api(
        "POST",
        f"/enterprise/platform/users/{SELLER}/withdrawals",
        body={"amount": balance["partner_balance"], "bank_account_id": bank_id},
        fake={"id": FAKE_WITHDRAWAL, "status": "completed", "fee": 4000, "net_amount": 996000},
    )
    print(
        f"withdrawal {withdrawal['id']} {withdrawal['status']}, fee {withdrawal['fee']}, to bank {withdrawal['net_amount']}"
    )
    again = api("GET", f"/enterprise/platform/users/{SELLER}/withdrawals/{withdrawal['id']}", fake={"status": "completed"})
    print(f"withdrawal status {again['status']}")


if __name__ == "__main__":
    try:
        main()
    except ApiError as err:
        sys.exit(f"{err}\n{err.body}")
