// One Platform API order in Sandbox: users, KYC, bank account, order, checkout,
// simulated payment, ship, release, balance, withdrawal.
//
//   node platform-flow.js --dry-run      print the requests only
//   REKBERPAY_API_KEY=rpe_test_... node platform-flow.js
//   ... node platform-flow.js --confirm  release with your own confirm (needs orders:confirm)
//
// The key needs read, write, users, kyc, orders, balance:read and withdraw.
import { api, ApiError, DRY_RUN, step } from './lib.js';

const SELLER = 'seller-2001';
const BUYER = 'buyer-1001';
const FAKE = {
    deal: '3e4f5a6b-7c8d-4e9f-a0b1-c2d3e4f5a6b7',
    milestone: '4f5a6b7c-8d9e-4fa0-b1c2-d3e4f5a6b7c8',
    bank: '5a6b7c8d-9e0f-4a1b-8c2d-3e4f5a6b7c8d',
    withdrawal: '6b7c8d9e-0f1a-4b2c-9d3e-4f5a6b7c8d9e',
};
// A 1x1 PNG: the Sandbox accepts any small real image for KYC.
const PNG_1PX = Buffer.from(
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==',
    'base64',
);

async function main() {
    if (DRY_RUN) console.log('Dry-run: no request is sent. Set REKBERPAY_API_KEY=rpe_test_... to run it for real.');

    step('1. Check the Platform terms');
    const settings = await api('GET', '/enterprise/platform/settings', { fake: { enabled: true, frozen: false } });
    console.log(`enabled=${settings.enabled} frozen=${settings.frozen}`);

    step('2. Create the seller and the buyer');
    for (const [ref, email, name] of [
        [SELLER, 'budi.seller@example.com', 'Budi Santoso'],
        [BUYER, 'sari.buyer@example.com', 'Sari Wulandari'],
    ]) {
        const user = await api('POST', '/enterprise/platform/users', {
            body: { partner_user_ref: ref, email, full_name: name },
            fake: { partner_user_ref: ref, link_status: 'active' },
        });
        console.log(`${user.partner_user_ref}: ${user.link_status}`);
        if (user.link_status !== 'active') {
            // A ref you unlinked before (or an email that already has an account) waits for the person to accept.
            console.error(`${ref} is ${user.link_status}. Open ${user.connect_url ?? 'its connect link'} to accept, or use a new ref and email.`);
            process.exit(1);
        }
    }

    step('3. Verify the seller (Sandbox KYC with a test NIK ending in 0000)');
    const form = new FormData();
    const fields = {
        kyc_id_type: 'ktp',
        kyc_full_name_ktp: 'Budi Santoso',
        kyc_nik: '3171014501900000',
        kyc_whatsapp: '081234567890',
        kyc_province: 'DKI Jakarta',
        kyc_city: 'Jakarta Selatan',
        kyc_district: 'Kebayoran Baru',
        kyc_subdistrict: 'Senayan',
        kyc_street_address: 'Jl. Asia Afrika No. 8',
        kyc_bank_name: 'bca',
        kyc_account_number: '1234567890',
    };
    for (const [k, v] of Object.entries(fields)) form.append(k, v);
    form.append('front', new Blob([PNG_1PX], { type: 'image/png' }), 'front.png');
    form.append('selfie', new Blob([PNG_1PX], { type: 'image/png' }), 'selfie.png');
    try {
        await api('POST', `/enterprise/platform/users/${SELLER}/kyc`, { form });
        const kyc = await api('POST', `/enterprise/platform/users/${SELLER}/kyc/simulate`, {
            body: { result: 'approved' },
            fake: { kyc_status: 'verified' },
        });
        console.log(`KYC: ${kyc.kyc_status}`);
    } catch (err) {
        // A second run: the seller is already verified.
        if (!(err instanceof ApiError && err.code === 'KYC_LOCKED')) throw err;
        console.log('KYC already pending or verified');
    }

    step('4. Add the seller payout bank account (starts a 24 hour cooling-off)');
    let bankId;
    try {
        const bank = await api('POST', `/enterprise/platform/users/${SELLER}/bank-accounts`, {
            body: { bank_code: 'BCA', account_number: '1234567890', holder_name: 'Budi Santoso' },
            fake: { id: FAKE.bank, usable: false },
        });
        bankId = bank.id;
    } catch (err) {
        if (!(err instanceof ApiError && err.code === 'BANK_ACCOUNT_EXISTS')) throw err;
        bankId = err.body.error.bank_account_id;
    }
    console.log(`bank account ${bankId}`);

    step('5. Create the order');
    const deal = await api('POST', '/enterprise/platform/deals', {
        body: {
            buyer_ref: BUYER,
            seller_ref: SELLER,
            title: 'Custom teak desk',
            partner_order_ref: `ORD-${Date.now()}`, // unique per workspace
            milestones: [{ title: 'Full payment', amount: 1000000 }],
        },
        fake: { id: FAKE.deal, status: 'awaiting_funding', milestones: [{ id: FAKE.milestone, payout_amount: 1000000 }] },
    });
    const milestone = deal.milestones[0];
    const msPath = `/enterprise/platform/deals/${deal.id}/milestones/${milestone.id}`;
    console.log(`deal ${deal.id} ${deal.status}, seller gets ${milestone.payout_amount}`);

    step('6. Get a checkout link and pay it with test money');
    const checkout = await api('POST', `${msPath}/checkout`, {
        fake: { url: 'https://rekberpay.com/checkout/p/<checkout-token>' },
    });
    console.log(`send the buyer to ${checkout.url}`);
    const token = checkout.url.split('/checkout/p/')[1];
    // No API key here: the checkout token is the credential.
    const paid = await api('POST', `/platform/checkout/${token}/simulate`, {
        auth: false,
        fake: { milestone_status: 'paid', is_test: true },
    });
    console.log(`milestone ${paid.milestone_status}`);

    step('7. Ship');
    const shipped = await api('POST', `${msPath}/ship`, {
        body: { courier: 'JNE', tracking_number: `JNE${Date.now()}` },
        fake: { status: 'shipped' },
    });
    console.log(`milestone ${shipped.status}, auto release at ${shipped.auto_release_at ?? '(dry-run)'}`);

    step('8. Release');
    let released;
    if (process.argv.includes('--confirm')) {
        // Your own confirm for the buyer. Needs orders:confirm, which RekberPay must allow first.
        released = await api('POST', `${msPath}/confirm`, { body: {}, fake: { status: 'released' } });
        if (released.status === 'release_pending') {
            // Your workspace has a confirm wait: the money moves at release_at. Sandbox shortcut: run it out now.
            console.log(`milestone release_pending until ${released.release_at}`);
            released = await api('POST', `${msPath}/simulate/advance-time`, { body: {} });
        }
    } else {
        // Sandbox shortcut: run the automatic release clock out now.
        released = await api('POST', `${msPath}/simulate/advance-time`, { body: {}, fake: { status: 'released' } });
    }
    console.log(`milestone ${released.status}`);

    step('9. Read the seller balance');
    const balance = await api('GET', `/enterprise/platform/users/${SELLER}/balance`, {
        fake: { partner_balance: 1000000 },
    });
    console.log(`partner_balance ${balance.partner_balance}`);

    step('10. Pay the seller out');
    await api('POST', `/enterprise/platform/users/${SELLER}/bank-accounts/${bankId}/simulate/skip-cooling-off`, {
        body: {},
        fake: { id: bankId, usable: true },
    });
    const withdrawal = await api('POST', `/enterprise/platform/users/${SELLER}/withdrawals`, {
        body: { amount: balance.partner_balance, bank_account_id: bankId },
        fake: { id: FAKE.withdrawal, status: 'completed', fee: 4000, net_amount: 996000 },
    });
    console.log(`withdrawal ${withdrawal.id} ${withdrawal.status}, fee ${withdrawal.fee}, to bank ${withdrawal.net_amount}`);
    const again = await api('GET', `/enterprise/platform/users/${SELLER}/withdrawals/${withdrawal.id}`, {
        fake: { status: 'completed' },
    });
    console.log(`withdrawal status ${again.status}`);
}

main().catch((err) => {
    console.error(err instanceof ApiError ? `${err.message}\n${JSON.stringify(err.body, null, 2)}` : err);
    process.exit(1);
});
