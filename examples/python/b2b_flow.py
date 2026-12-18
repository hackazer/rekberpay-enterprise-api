"""One B2B escrow milestone in Sandbox: counterparty, payout account, deal,
activate, fund with test money, deliver, approve, release.

    python3 b2b_flow.py --dry-run
    REKBERPAY_API_KEY=rpe_test_... python3 b2b_flow.py

The key needs read and write. It acts with its creator's role: fund, approve and release need finance or higher.
"""
import sys
import time

from rekberpay_client import DRY_RUN, ApiError, api, step


def main():
    if DRY_RUN:
        print("Dry-run: no request is sent. Set REKBERPAY_API_KEY=rpe_test_... to run it for real.")

    step("1. Add the counterparty")
    try:
        cp = api(
            "POST",
            "/enterprise/counterparties",
            body={
                "name": "PT Contoh Pemasok",
                "country_code": "ID",
                "relationship": "vendor",
                "contact_email": "billing@pemasok.example",
            },
            fake={"id": "65a9cb75-cdda-42b1-ba52-92556224d81a"},
        )
        counterparty_id = cp["id"]
    except ApiError as err:
        # A second run: reuse the counterparty you already have.
        if err.code != "DUPLICATE_COUNTERPARTY":
            raise
        counterparty_id = err.body["error"]["existing"][0]["id"]
    print(f"counterparty {counterparty_id}")

    step("2. Add its payout account (verified at once in Sandbox)")
    instruction = api(
        "POST",
        "/enterprise/payout-instructions",
        body={
            "label": "Pemasok main account",
            "counterparty_id": counterparty_id,
            "currency": "IDR",
            "bank_name": "Bank Contoh",
            "account_number": "1234567890",
            "account_holder": "PT Contoh Pemasok",
            "country_code": "ID",
        },
        fake={"id": "07fe6fe5-8633-4713-af38-63e30ff1405a", "status": "verified"},
    )
    print(f"payout instruction {instruction['id']} {instruction['status']}")

    step("3. Create and activate the deal")
    created = api(
        "POST",
        "/enterprise/deals",
        body={
            "title": "Packaging line retrofit",
            "external_ref": f"PO-{int(time.time() * 1000)}",
            "counterparty_id": counterparty_id,
            "currency": "IDR",
            "funding_mode": "upfront",
            "milestones": [{"title": "Design sign-off", "amount": 10000000}],
        },
        fake={
            "deal": {"id": "00fd2881-a2e2-4def-8d22-c7b2470b7a89", "status": "draft"},
            "milestones": [{"id": "51191549-0ebf-4426-8a01-7e5dd8cf6f3c"}],
        },
    )
    deal_id = created["deal"]["id"]
    milestone_id = created["milestones"][0]["id"]
    api("POST", f"/enterprise/deals/{deal_id}/activate", body={})
    print(f"deal {deal_id} activated")

    step("4. Fund it with test money")
    funded = api("POST", f"/enterprise/deals/{deal_id}/fund", body={"reference": "TEST-001"}, fake={"deal_status": "funded"})
    print(f"deal {funded['deal_status']}")

    step("5. Deliver, approve and release")
    api(
        "POST",
        f"/enterprise/deals/{deal_id}/milestones/{milestone_id}/submit-evidence",
        body={"evidence_summary": "Design drawings signed by both sides on site."},
    )
    # In Live the deliverer cannot approve: use a second admin's key there.
    api("POST", f"/enterprise/approvals/{milestone_id}/decide", body={"decision": "approved"})
    approval = api("GET", f"/enterprise/approvals/{milestone_id}", fake={"proposed": {"payout_amount": 10000000}})
    release = api(
        "POST",
        f"/enterprise/deals/{deal_id}/milestones/{milestone_id}/release",
        body={"splits": [{"payout_instruction_id": instruction["id"], "amount": approval["proposed"]["payout_amount"]}]},
        fake={"status": "released", "disbursements": [{"status": "settled"}]},
    )
    print(f"milestone {release['status']}, payout {release['disbursements'][0]['status']}")


if __name__ == "__main__":
    try:
        main()
    except ApiError as err:
        sys.exit(f"{err}\n{err.body}")
