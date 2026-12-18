// One B2B escrow milestone in Sandbox: counterparty, payout account, deal,
// activate, fund with test money, deliver, approve, release.
//
//   node b2b-flow.js --dry-run
//   REKBERPAY_API_KEY=rpe_test_... node b2b-flow.js
//
// The key needs read and write. It acts with its creator's role: fund, approve and release need finance or higher.
import { api, ApiError, DRY_RUN, step } from './lib.js';

async function main() {
    if (DRY_RUN) console.log('Dry-run: no request is sent. Set REKBERPAY_API_KEY=rpe_test_... to run it for real.');

    step('1. Add the counterparty');
    let counterpartyId;
    try {
        const cp = await api('POST', '/enterprise/counterparties', {
            body: { name: 'PT Contoh Pemasok', country_code: 'ID', relationship: 'vendor', contact_email: 'billing@pemasok.example' },
            fake: { id: '65a9cb75-cdda-42b1-ba52-92556224d81a' },
        });
        counterpartyId = cp.id;
    } catch (err) {
        // A second run: reuse the counterparty you already have.
        if (!(err instanceof ApiError && err.code === 'DUPLICATE_COUNTERPARTY')) throw err;
        counterpartyId = err.body.error.existing[0].id;
    }
    console.log(`counterparty ${counterpartyId}`);

    step('2. Add its payout account (verified at once in Sandbox)');
    const instruction = await api('POST', '/enterprise/payout-instructions', {
        body: {
            label: 'Pemasok main account',
            counterparty_id: counterpartyId,
            currency: 'IDR',
            bank_name: 'Bank Contoh',
            account_number: '1234567890',
            account_holder: 'PT Contoh Pemasok',
            country_code: 'ID',
        },
        fake: { id: '07fe6fe5-8633-4713-af38-63e30ff1405a', status: 'verified' },
    });
    console.log(`payout instruction ${instruction.id} ${instruction.status}`);

    step('3. Create and activate the deal');
    const created = await api('POST', '/enterprise/deals', {
        body: {
            title: 'Packaging line retrofit',
            external_ref: `PO-${Date.now()}`,
            counterparty_id: counterpartyId,
            currency: 'IDR',
            funding_mode: 'upfront',
            milestones: [{ title: 'Design sign-off', amount: 10000000 }],
        },
        fake: { deal: { id: '00fd2881-a2e2-4def-8d22-c7b2470b7a89', status: 'draft' }, milestones: [{ id: '51191549-0ebf-4426-8a01-7e5dd8cf6f3c' }] },
    });
    const dealId = created.deal.id;
    const milestoneId = created.milestones[0].id;
    await api('POST', `/enterprise/deals/${dealId}/activate`, { body: {} });
    console.log(`deal ${dealId} activated`);

    step('4. Fund it with test money');
    const funded = await api('POST', `/enterprise/deals/${dealId}/fund`, {
        body: { reference: 'TEST-001' },
        fake: { deal_status: 'funded' },
    });
    console.log(`deal ${funded.deal_status}`);

    step('5. Deliver, approve and release');
    await api('POST', `/enterprise/deals/${dealId}/milestones/${milestoneId}/submit-evidence`, {
        body: { evidence_summary: 'Design drawings signed by both sides on site.' },
    });
    // In Live the deliverer cannot approve: use a second admin's key there.
    await api('POST', `/enterprise/approvals/${milestoneId}/decide`, { body: { decision: 'approved' } });
    const approval = await api('GET', `/enterprise/approvals/${milestoneId}`, {
        fake: { proposed: { payout_amount: 10000000 } },
    });
    const release = await api('POST', `/enterprise/deals/${dealId}/milestones/${milestoneId}/release`, {
        body: { splits: [{ payout_instruction_id: instruction.id, amount: approval.proposed.payout_amount }] },
        fake: { status: 'released', disbursements: [{ status: 'settled' }] },
    });
    console.log(`milestone ${release.status}, payout ${release.disbursements[0].status}`);
}

main().catch((err) => {
    console.error(err instanceof ApiError ? `${err.message}\n${JSON.stringify(err.body, null, 2)}` : err);
    process.exit(1);
});
