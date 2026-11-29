import hashlib
import hmac
import json
from datetime import timedelta
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.db.models import Sum
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from events.models import Venue, Event, Enquiry
from payments.models import (
    LedgerEntry,
    PaymentProviderAccount,
    PaymentWebhookEvent,
    VendorTransfer,
)
from users.models import Subscription

User = get_user_model()


class OptionBIntegratedPaymentTests(TestCase):
    def setUp(self):
        self.api = APIClient()
        self.admin = User.objects.create_user(username='pay_adm', email='pa@e.com', password='Password123!', role='ADMIN')
        self.vendor = User.objects.create_user(username='pay_vend', email='pv@e.com', password='Password123!', role='CLIENT')
        self.couple = User.objects.create_user(username='pay_cpl', email='pc@e.com', password='Password123!', role='USER')
        self.other = User.objects.create_user(username='pay_other', email='po@e.com', password='Password123!', role='USER')
        Subscription.objects.create(client=self.vendor, period='6 months', status='APPROVED')
        self.venue = Venue.objects.create(name='Fort Kochi Courtyard', address='Kochi, Kerala', capacity=200)
        self.event = Event.objects.create(
            title='Golden Hour Photography',
            description='Editorial wedding coverage',
            category='PHOTOGRAPHY',
            venue=self.venue,
            client=self.vendor,
            date=timezone.now() + timedelta(days=120),
            price=Decimal('100000.00'),
        )
        self.enquiry = Enquiry.objects.create(
            event=self.event,
            user=self.couple,
            event_date=(timezone.now() + timedelta(days=120)).date(),
            quote_amount=Decimal('100000.00'),
            status=Enquiry.Status.QUOTE,
        )

    def _sign_razorpay(self, raw_bytes: bytes) -> str:
        return hmac.new(b'razorpay_test_webhook_secret', raw_bytes, hashlib.sha256).hexdigest()

    def test_end_to_end_option_b_split_settlement_webhook_ledger_and_refund(self):
        # 1. Unauthorized outsider cannot read payment summary
        self.api.force_authenticate(user=self.other)
        self.assertEqual(self.api.get(f'/api/v1/bookings/{self.enquiry.id}/payment-summary/').status_code, 403)

        # 2. Couple accepts quotation & sees snapshotted 4% commission + 3 milestones (30k / 50k / 20k)
        self.api.force_authenticate(user=self.couple)
        acc = self.api.post(f'/api/v1/bookings/{self.enquiry.id}/accept-quote/', {}, format='json')
        self.assertEqual(acc.status_code, 200)
        self.assertEqual(acc.data['commission_rate_bps'], 400)
        milestones = acc.data['milestones']
        self.assertEqual(len(milestones), 3)
        ms1 = milestones[0]
        self.assertEqual(ms1['amount_paise'], 3000000)      # Rs 30,000 in paise
        self.assertEqual(ms1['commission_paise'], 120000)   # Rs 1,200 (4%)
        self.assertEqual(ms1['vendor_share_paise'], 2880000)  # Rs 28,800 (96%)

        # 3. Checkout blocked when vendor onboarding not APPROVED
        blocked = self.api.post(f"/api/v1/milestones/{ms1['id']}/checkout/", {}, format='json')
        self.assertEqual(blocked.status_code, 400)

        # 4. Vendor submits onboarding -> Admin approves APPROVED
        self.api.force_authenticate(user=self.vendor)
        onb = self.api.post('/api/v1/vendor/payment-onboarding/', {'provider': 'RAZORPAY_ROUTE', 'business_name': 'Golden Hour Studio'}, format='json')
        self.assertEqual(onb.status_code, 201)
        self.assertEqual(onb.data['onboarding_status'], 'PENDING_REVIEW')

        # Still blocked while PENDING_REVIEW
        self.api.force_authenticate(user=self.couple)
        self.assertEqual(self.api.post(f"/api/v1/milestones/{ms1['id']}/checkout/", {}, format='json').status_code, 400)

        # Admin approves vendor provider account
        self.api.force_authenticate(user=self.admin)
        apr = self.api.post(f'/api/v1/admin/vendors/{self.vendor.id}/approve-onboarding/', {'onboarding_status': 'APPROVED'}, format='json')
        self.assertEqual(apr.data['onboarding_status'], 'APPROVED')

        # 5. Couple initiates idempotent checkout
        self.api.force_authenticate(user=self.couple)
        chk1 = self.api.post(f"/api/v1/milestones/{ms1['id']}/checkout/", {'idempotency_key': 'idem-ms1-a'}, format='json')
        self.assertEqual(chk1.status_code, 201)
        order_id = chk1.data['provider_order_id']
        # Same idempotency key returns identical order without duplication
        chk2 = self.api.post(f"/api/v1/milestones/{ms1['id']}/checkout/", {'idempotency_key': 'idem-ms1-a'}, format='json')
        self.assertEqual(chk2.data['provider_order_id'], order_id)
        # Booking is still QUOTE (not prematurely confirmed prior to webhook!)
        self.enquiry.refresh_from_db()
        self.assertEqual(self.enquiry.status, Enquiry.Status.QUOTE)

        # 6. Webhook rejects invalid signature and rejects tampered amount
        self.api.force_authenticate(user=None)
        bad_raw = json.dumps({'event_id': 'evt_bad', 'event': 'payment.captured', 'provider_order_id': order_id}).encode()
        self.assertEqual(
            self.api.post('/api/v1/webhooks/razorpay/', data=bad_raw, content_type='application/json', HTTP_X_RAZORPAY_SIGNATURE='tampered').status_code,
            401,
        )
        mismatch_raw = json.dumps({
            'event_id': 'evt_mismatch', 'event': 'payment.captured', 'provider_order_id': order_id, 'amount_paise': 100
        }).encode()
        self.assertEqual(
            self.api.post('/api/v1/webhooks/razorpay/', data=mismatch_raw, content_type='application/json', HTTP_X_RAZORPAY_SIGNATURE=self._sign_razorpay(mismatch_raw)).status_code,
            400,
        )

        # 7. Valid signed Razorpay webhook confirms payment, creates ledger + transfer
        cap_raw = json.dumps({
            'event_id': 'evt_cap_1',
            'event': 'payment.captured',
            'provider_order_id': order_id,
            'provider_payment_id': 'pay_rzp_1001',
            'amount_paise': 3000000,
            'method': 'UPI',
        }).encode()
        wh_ok = self.api.post('/api/v1/webhooks/razorpay/', data=cap_raw, content_type='application/json', HTTP_X_RAZORPAY_SIGNATURE=self._sign_razorpay(cap_raw))
        self.assertEqual(wh_ok.status_code, 200)
        self.assertEqual(wh_ok.data['status'], 'PROCESSED')

        # Duplicate webhook replay is safely ignored
        wh_dup = self.api.post('/api/v1/webhooks/razorpay/', data=cap_raw, content_type='application/json', HTTP_X_RAZORPAY_SIGNATURE=self._sign_razorpay(cap_raw))
        self.assertEqual(wh_dup.data['status'], 'IGNORED_DUPLICATE')

        self.enquiry.refresh_from_db()
        self.assertEqual(self.enquiry.status, Enquiry.Status.CONFIRMED)
        transfer = VendorTransfer.objects.get(enquiry=self.enquiry)
        self.assertEqual(transfer.amount_paise, 2880000)
        self.assertEqual(transfer.status, VendorTransfer.Status.TRANSFER_INITIATED)

        # Simulate transfer.settled webhook -> updates separate settlement state cleanly
        set_raw = json.dumps({
            'event_id': 'evt_set_1', 'event': 'transfer.settled', 'provider_transfer_id': transfer.provider_transfer_id
        }).encode()
        self.assertEqual(
            self.api.post('/api/v1/webhooks/razorpay/', data=set_raw, content_type='application/json', HTTP_X_RAZORPAY_SIGNATURE=self._sign_razorpay(set_raw)).status_code,
            200,
        )
        transfer.refresh_from_db()
        self.assertEqual(transfer.status, VendorTransfer.Status.SETTLED)

        # 8. Partial refund after settlement -> reverses proportional commission & logs vendor receivable
        self.api.force_authenticate(user=self.couple)
        ref_req = self.api.post(f'/api/v1/bookings/{self.enquiry.id}/refund-requests/', {'amount_paise': 1000000, 'reason': 'Package downgrade'}, format='json')
        self.assertEqual(ref_req.status_code, 201)

        self.api.force_authenticate(user=self.admin)
        ref_app = self.api.post(f"/api/v1/admin/refunds/{ref_req.data['id']}/approve/", {}, format='json')
        self.assertEqual(ref_app.status_code, 200)
        self.assertEqual(ref_app.data['status'], 'PROCESSED')
        self.assertEqual(ref_app.data['allocation']['platform_commission_paise'], 40000)
        self.assertEqual(ref_app.data['allocation']['vendor_receivable_paise'], 960000)

        # Verify over-refund is blocked
        excess = self.api.post(f'/api/v1/bookings/{self.enquiry.id}/refund-requests/', {'amount_paise': 2500000, 'reason': 'Excess'}, format='json')
        if excess.status_code == 201:
            self.assertEqual(self.api.post(f"/api/v1/admin/refunds/{excess.data['id']}/approve/", {}, format='json').status_code, 400)

        # 9. Verify double-entry ledger globally balances (Debits == Credits) and reconciliation passes
        debits = LedgerEntry.objects.filter(direction='DEBIT').aggregate(s=Sum('amount_paise'))['s']
        credits = LedgerEntry.objects.filter(direction='CREDIT').aggregate(s=Sum('amount_paise'))['s']
        self.assertEqual(debits, credits)
        self.assertEqual(debits, 4000000)

        recon = self.api.post('/api/v1/admin/reconciliation/', {'provider': 'RAZORPAY_ROUTE'}, format='json')
        self.assertEqual(recon.status_code, 201)
        self.assertEqual(recon.data['status'], 'MATCHED')
