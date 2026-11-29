import hashlib
import json
import time
from decimal import Decimal
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from events.models import Dispute, Enquiry, PaymentOrder, PaymentTransaction
from events.serializers import DisputeSerializer, PaymentTransactionSerializer
from interactions.models import Notification
from .models import (
    BookingPaymentPlan,
    CommissionEntry,
    LedgerTransaction,
    PaymentMilestone,
    PaymentProviderAccount,
    PaymentReconciliation,
    PaymentWebhookEvent,
    RefundRecord,
    VendorTransfer,
)
from .providers import get_provider_adapter
from .serializers import (
    BookingPaymentPlanSerializer,
    CommissionEntrySerializer,
    LedgerTransactionSerializer,
    PaymentMilestoneSerializer,
    PaymentProviderAccountSerializer,
    PaymentReconciliationSerializer,
    RefundRecordSerializer,
    VendorTransferSerializer,
)
from .services import (
    approve_and_process_refund,
    capture_milestone_authoritatively,
    check_vendor_payment_eligibility,
    compute_cancellation_refund_pct,
    get_or_build_payment_plan,
    paise_to_rupees,
    run_reconciliation,
    to_paise,
)


class IsAdminRole(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == 'ADMIN'


def _assert_enquiry_party(user, enquiry, allow_vendor=True):
    is_owner = enquiry.user == user
    is_vendor = allow_vendor and enquiry.event.client == user
    if not (is_owner or is_vendor or user.role == 'ADMIN'):
        raise PermissionDenied('Not authorized to access payment records for this booking.')


# ==================== COUPLE APIs ====================

class BookingAcceptQuoteView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        enquiry = Enquiry.objects.select_related('event', 'event__client').filter(id=pk).first()
        if not enquiry:
            return Response({'error': 'Booking enquiry not found.'}, status=404)
        _assert_enquiry_party(request.user, enquiry, allow_vendor=False)
        plan = get_or_build_payment_plan(enquiry)
        plan.terms_accepted_at = timezone.now()
        plan.accepted_by = request.user
        if plan.status == BookingPaymentPlan.Status.QUOTED:
            plan.status = BookingPaymentPlan.Status.ACCEPTED
        plan.save(update_fields=['terms_accepted_at', 'accepted_by', 'status', 'updated_at'])
        return Response(BookingPaymentPlanSerializer(plan).data)


class BookingPaymentSummaryView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        enquiry = Enquiry.objects.select_related('event', 'event__client').filter(id=pk).first()
        if not enquiry:
            return Response({'error': 'Booking enquiry not found.'}, status=404)
        _assert_enquiry_party(request.user, enquiry)
        plan = get_or_build_payment_plan(enquiry)
        txs = PaymentTransaction.objects.filter(enquiry=enquiry).order_by('-created_at')
        eligible, acct, reason = check_vendor_payment_eligibility(enquiry.event.client)
        paid_paise = sum(to_paise(t.amount) for t in txs if t.status == PaymentTransaction.Status.SUCCEEDED and t.kind != PaymentTransaction.Kind.REFUND)
        refund_pct, policy_label = compute_cancellation_refund_pct(enquiry.event_date)

        return Response({
            'booking_ref': f'EY-{1000 + enquiry.id}',
            'enquiry_id': enquiry.id,
            'vendor_name': enquiry.event.client.username,
            'service_title': enquiry.event.title,
            'event_date': enquiry.event_date,
            'status': enquiry.status,
            'vendor_payment_eligible': eligible,
            'vendor_onboarding_status': acct.onboarding_status if acct else 'NOT_STARTED',
            'vendor_eligibility_note': reason,
            'plan': BookingPaymentPlanSerializer(plan).data,
            'paid_inr': paise_to_rupees(paid_paise),
            'remaining_inr': paise_to_rupees(max(0, plan.total_paise - paid_paise)),
            'current_refund_estimate_pct': refund_pct,
            'current_refund_policy_label': policy_label,
            'transactions': PaymentTransactionSerializer(txs, many=True).data,
        })


class BookingMilestonesView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        enquiry = Enquiry.objects.select_related('event').filter(id=pk).first()
        if not enquiry:
            return Response({'error': 'Booking not found.'}, status=404)
        _assert_enquiry_party(request.user, enquiry)
        plan = get_or_build_payment_plan(enquiry)
        return Response(PaymentMilestoneSerializer(plan.milestones.all(), many=True).data)


class MilestoneCheckoutView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request, pk):
        milestone = PaymentMilestone.objects.select_related(
            'payment_plan', 'payment_plan__enquiry', 'payment_plan__enquiry__event', 'payment_plan__enquiry__event__client'
        ).filter(id=pk).first()
        if not milestone:
            return Response({'error': 'Milestone not found.'}, status=404)

        enquiry = milestone.payment_plan.enquiry
        _assert_enquiry_party(request.user, enquiry, allow_vendor=False)

        if milestone.status == PaymentMilestone.Status.CAPTURED:
            return Response({'error': 'This milestone is already paid.'}, status=400)
        if not milestone.payment_plan.terms_accepted_at:
            return Response({'error': 'Please accept quotation terms & cancellation policy before payment.'}, status=400)

        vendor = enquiry.event.client
        eligible, acct, reason = check_vendor_payment_eligibility(vendor)
        if not eligible:
            return Response({'error': reason}, status=400)

        idemp = (request.data.get('idempotency_key') or f"ms_{milestone.id}_{milestone.amount_paise}").strip()
        if milestone.status == PaymentMilestone.Status.PROCESSING and milestone.idempotency_key == idemp and milestone.provider_order_id:
            return Response({
                'status': 'PAYMENT_PROCESSING',
                'provider': acct.provider,
                'provider_order_id': milestone.provider_order_id,
                'amount_paise': milestone.amount_paise,
                'amount_inr': paise_to_rupees(milestone.amount_paise),
                'currency': 'INR',
                'milestone': PaymentMilestoneSerializer(milestone).data,
            })

        adapter = get_provider_adapter(acct.provider)
        prov_order = adapter.create_split_order({
            'amount_paise': milestone.amount_paise,
            'vendor_share_paise': milestone.vendor_share_paise,
            'commission_paise': milestone.commission_paise,
            'provider_account_id': acct.provider_account_id,
            'currency': 'INR',
        })

        PaymentOrder.objects.update_or_create(
            order_id=prov_order['provider_order_id'],
            defaults={
                'enquiry': enquiry,
                'payer': request.user,
                'gateway': 'RAZORPAY' if 'RAZORPAY' in acct.provider else 'SANDBOX',
                'kind': 'DEPOSIT' if milestone.sequence == 1 else 'BALANCE',
                'amount': Decimal(milestone.amount_paise) / Decimal('100'),
                'currency': 'INR',
                'status': PaymentOrder.Status.CREATED,
            }
        )

        milestone.status = PaymentMilestone.Status.PROCESSING
        milestone.idempotency_key = idemp
        milestone.provider_order_id = prov_order['provider_order_id']
        milestone.save(update_fields=['status', 'idempotency_key', 'provider_order_id'])

        return Response({
            'status': 'CREATED',
            'provider': acct.provider,
            'provider_order_id': prov_order['provider_order_id'],
            'amount_paise': milestone.amount_paise,
            'amount_inr': paise_to_rupees(milestone.amount_paise),
            'currency': 'INR',
            'milestone': PaymentMilestoneSerializer(milestone).data,
        }, status=201)


class AuthoritativePaymentStatusView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        tx = PaymentTransaction.objects.select_related('enquiry', 'enquiry__event').filter(id=pk).first()
        if not tx:
            return Response({'error': 'Payment record not found.'}, status=404)
        if tx.enquiry:
            _assert_enquiry_party(request.user, tx.enquiry)
        elif tx.payer != request.user and request.user.role != 'ADMIN':
            raise PermissionDenied()
        return Response(PaymentTransactionSerializer(tx).data)


class PaymentReceiptView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        tx = PaymentTransaction.objects.select_related('enquiry', 'enquiry__event', 'enquiry__event__client').filter(id=pk).first()
        if not tx:
            return Response({'error': 'Payment not found.'}, status=404)
        if tx.enquiry:
            _assert_enquiry_party(request.user, tx.enquiry)
        plan = getattr(tx.enquiry, 'payment_plan', None) if tx.enquiry else None
        milestone = plan.milestones.filter(provider_payment_id=tx.gateway_reference).first() if plan and tx.gateway_reference else None
        balance_inr = 0.0
        if tx.enquiry and plan:
            paid = sum(float(t.amount) for t in tx.enquiry.payments.filter(status='SUCCEEDED').exclude(kind='REFUND'))
            balance_inr = max(0.0, round(plan.total_paise / 100 - paid, 2))
        return Response({
            'receipt_type': 'PAYMENT_RECEIPT',
            'notice': 'Official Payment Receipt (separate from Vendor GST Tax Invoice).',
            'booking_reference': f'EY-{1000 + tx.enquiry.id}' if tx.enquiry else tx.transaction_id,
            'vendor_name': tx.enquiry.event.client.username if tx.enquiry else tx.event.client.username,
            'service_title': tx.event.title,
            'amount_inr': float(tx.amount),
            'payment_date': tx.created_at,
            'payment_method': tx.method,
            'provider_reference': tx.gateway_reference or tx.transaction_id,
            'milestone': milestone.description if milestone else tx.kind,
            'remaining_balance_inr': balance_inr,
            'cancellation_policy': plan.cancellation_policy_snapshot if plan else {},
        })


class CoupleRefundRequestView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        enquiry = Enquiry.objects.select_related('event').filter(id=pk).first()
        if not enquiry:
            return Response({'error': 'Booking not found.'}, status=404)
        _assert_enquiry_party(request.user, enquiry)

        ptx = PaymentTransaction.objects.filter(
            enquiry=enquiry, status=PaymentTransaction.Status.SUCCEEDED
        ).exclude(kind=PaymentTransaction.Kind.REFUND).order_by('-created_at').first()
        if not ptx:
            return Response({'error': 'No captured payment found for this booking.'}, status=400)

        pct, tier_label = compute_cancellation_refund_pct(enquiry.event_date)
        requested_paise = request.data.get('amount_paise')
        if requested_paise is None:
            requested_paise = (to_paise(ptx.amount) * (pct or 50)) // 100
        requested_paise = int(requested_paise)
        if requested_paise <= 0 or requested_paise > to_paise(ptx.amount):
            return Response({'error': 'Invalid refund amount.'}, status=400)

        refund = RefundRecord.objects.create(
            enquiry=enquiry,
            payment_transaction=ptx,
            requested_by=request.user,
            amount_paise=requested_paise,
            reason=(request.data.get('reason') or 'Booking cancellation request')[:255],
            policy_tier_label=tier_label,
            status=RefundRecord.Status.REQUESTED,
        )
        return Response(RefundRecordSerializer(refund).data, status=201)


# ==================== VENDOR APIs ====================

class VendorPaymentOnboardingView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        if request.user.role not in ['CLIENT', 'ADMIN']:
            raise PermissionDenied('Only vendor accounts can onboard for marketplace settlements.')
        provider = request.data.get('provider', PaymentProviderAccount.Provider.RAZORPAY_ROUTE)
        business_name = (request.data.get('business_name') or request.user.username).strip()
        pan_masked = (request.data.get('pan_masked') or 'XXXXX0000X').strip()[:16]
        gstin = (request.data.get('gstin') or '').strip()[:15]

        acct, _ = PaymentProviderAccount.objects.get_or_create(vendor=request.user)
        adapter = get_provider_adapter(provider)
        prov_resp = adapter.create_linked_account({'vendor_id': request.user.id, 'business_name': business_name})

        acct.provider = provider
        acct.provider_account_id = prov_resp['provider_account_id']
        acct.business_name = business_name
        acct.pan_masked = pan_masked
        acct.gstin = gstin
        acct.onboarding_status = prov_resp['onboarding_status']
        acct.capabilities = prov_resp['capabilities']
        acct.submitted_at = timezone.now()
        acct.save()
        return Response(PaymentProviderAccountSerializer(acct).data, status=201)


class VendorPaymentAccountView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        acct = PaymentProviderAccount.objects.filter(vendor=request.user).first()
        if not acct:
            return Response({
                'vendor_name': request.user.username,
                'provider': 'RAZORPAY_ROUTE',
                'onboarding_status': 'NOT_STARTED',
                'is_eligible': False,
                'settlement_schedule_label': 'Provider T+2 working days',
            })
        return Response(PaymentProviderAccountSerializer(acct).data)


class VendorTransactionsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        txs = PaymentTransaction.objects.filter(event__client=request.user).select_related('event', 'payer', 'enquiry')
        return Response(PaymentTransactionSerializer(txs, many=True).data)


class VendorSettlementsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        transfers = VendorTransfer.objects.filter(vendor=request.user).select_related('enquiry__event', 'payment_transaction')
        return Response(VendorTransferSerializer(transfers, many=True).data)


class VendorCommissionSummaryView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        entries = CommissionEntry.objects.filter(enquiry__event__client=request.user, status=CommissionEntry.Status.ACCRUED)
        agg = entries.aggregate(
            gross=Sum('basis_paise'),
            comm=Sum('commission_paise'),
            fees=Sum('gateway_fee_paise'),
            gst=Sum('gateway_gst_paise'),
            net=Sum('vendor_share_paise'),
        )
        settled = VendorTransfer.objects.filter(
            vendor=request.user, status=VendorTransfer.Status.SETTLED
        ).aggregate(s=Sum('amount_paise'))['s'] or 0
        pending = VendorTransfer.objects.filter(
            vendor=request.user, status__in=[VendorTransfer.Status.PENDING, VendorTransfer.Status.TRANSFER_INITIATED, VendorTransfer.Status.TRANSFER_PROCESSED]
        ).aggregate(s=Sum('amount_paise'))['s'] or 0

        return Response({
            'gross_payments_inr': paise_to_rupees(agg['gross'] or 0),
            'platform_commission_inr': paise_to_rupees(agg['comm'] or 0),
            'gateway_fees_inr': paise_to_rupees((agg['fees'] or 0) + (agg['gst'] or 0)),
            'vendor_share_inr': paise_to_rupees(agg['net'] or 0),
            'settled_inr': paise_to_rupees(settled),
            'pending_settlement_inr': paise_to_rupees(pending),
            'default_commission_pct': 4.0,
            'entries': CommissionEntrySerializer(entries.select_related('enquiry__event')[:50], many=True).data,
        })


class VendorRefundsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        refunds = RefundRecord.objects.filter(enquiry__event__client=request.user).select_related('enquiry__event', 'allocation')
        return Response(RefundRecordSerializer(refunds, many=True).data)


# ==================== ADMIN PAYMENT OPERATIONS APIs ====================

class AdminPaymentsMonitorView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        txs = PaymentTransaction.objects.select_related('event', 'payer', 'enquiry')[:100]
        accounts = PaymentProviderAccount.objects.select_related('vendor')
        refunds = RefundRecord.objects.select_related('enquiry__event', 'requested_by', 'allocation')[:50]
        transfers = VendorTransfer.objects.select_related('vendor', 'enquiry__event', 'payment_transaction')[:100]
        return Response({
            'transactions': PaymentTransactionSerializer(txs, many=True).data,
            'vendor_accounts': PaymentProviderAccountSerializer(accounts, many=True).data,
            'refunds': RefundRecordSerializer(refunds, many=True).data,
            'transfers': VendorTransferSerializer(transfers, many=True).data,
        })


class AdminApproveOnboardingView(APIView):
    permission_classes = [IsAdminRole]

    def post(self, request, pk):
        acct = PaymentProviderAccount.objects.filter(vendor_id=pk).first()
        if not acct:
            return Response({'error': 'Vendor onboarding account not found.'}, status=404)
        new_status = request.data.get('onboarding_status', PaymentProviderAccount.OnboardingStatus.APPROVED)
        if new_status not in PaymentProviderAccount.OnboardingStatus.values:
            return Response({'error': 'Invalid onboarding status.'}, status=400)
        acct.onboarding_status = new_status
        if new_status == PaymentProviderAccount.OnboardingStatus.APPROVED:
            acct.approved_at = timezone.now()
        acct.review_notes = request.data.get('review_notes', acct.review_notes)
        acct.save()
        return Response(PaymentProviderAccountSerializer(acct).data)


class AdminApproveRefundView(APIView):
    permission_classes = [IsAdminRole]

    def post(self, request, pk):
        refund = RefundRecord.objects.select_related('enquiry', 'enquiry__event', 'payment_transaction').filter(id=pk).first()
        if not refund:
            return Response({'error': 'Refund request not found.'}, status=404)
        try:
            processed = approve_and_process_refund(refund, request.user)
            return Response(RefundRecordSerializer(processed).data)
        except ValueError as e:
            return Response({'error': str(e)}, status=400)


class AdminReconciliationView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        recs = PaymentReconciliation.objects.order_by('-created_at')[:20]
        return Response(PaymentReconciliationSerializer(recs, many=True).data)

    def post(self, request):
        provider = request.data.get('provider', 'RAZORPAY_ROUTE')
        rec = run_reconciliation(provider=provider)
        return Response(PaymentReconciliationSerializer(rec).data, status=201)


class AdminLedgerView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        ltx = LedgerTransaction.objects.prefetch_related('entries__account')[:50]
        return Response(LedgerTransactionSerializer(ltx, many=True).data)


class AdminDisputesMonitorView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        return Response(DisputeSerializer(Dispute.objects.select_related('enquiry__event', 'raised_by')[:100], many=True).data)


# ==================== WEBHOOK ENDPOINTS ====================

class ProviderWebhookView(APIView):
    """Public signed webhook processor for Razorpay Route & Cashfree Easy Split with idempotency & replay guard."""

    permission_classes = [permissions.AllowAny]
    provider_code = 'RAZORPAY_ROUTE'

    def post(self, request):
        raw_body = request.body
        adapter = get_provider_adapter(self.provider_code)
        sig_valid = adapter.verify_webhook_signature(raw_body, request.headers)
        if not sig_valid:
            PaymentWebhookEvent.objects.create(
                provider=self.provider_code,
                provider_event_id=f"invalid_{hashlib.sha256(raw_body).hexdigest()[:24]}_{int(time.time())}",
                event_type='INVALID_SIGNATURE',
                signature_valid=False,
                payload={},
                status=PaymentWebhookEvent.Status.REJECTED,
            )
            return Response({'error': 'Invalid webhook signature.'}, status=401)

        try:
            payload = json.loads(raw_body.decode('utf-8'))
        except Exception:
            return Response({'error': 'Invalid JSON payload.'}, status=400)

        event_id = str(payload.get('event_id') or payload.get('id') or '')
        event_type = str(payload.get('event') or payload.get('type') or 'payment.captured')
        if not event_id:
            return Response({'error': 'Missing unique event_id.'}, status=400)

        if PaymentWebhookEvent.objects.filter(provider_event_id=event_id).exists():
            return Response({'status': 'IGNORED_DUPLICATE', 'event_id': event_id}, status=200)

        ev = PaymentWebhookEvent.objects.create(
            provider=self.provider_code,
            provider_event_id=event_id,
            event_type=event_type,
            signature_valid=True,
            payload=payload,
            status=PaymentWebhookEvent.Status.RECEIVED,
        )

        order_id = payload.get('provider_order_id') or ''
        payment_id = payload.get('provider_payment_id') or f"pay_{event_id}"
        method = payload.get('method', 'UPI')

        milestone = PaymentMilestone.objects.filter(provider_order_id=order_id).first()
        if event_type in ['payment.captured', 'PAYMENT_SUCCESS_WEBHOOK'] and milestone:
            # Verify amount & currency match when supplied by webhook
            wh_amount = payload.get('amount_paise')
            if wh_amount is not None and int(wh_amount) != milestone.amount_paise:
                ev.status = PaymentWebhookEvent.Status.FAILED
                ev.save(update_fields=['status'])
                return Response({'error': 'Amount mismatch against milestone.'}, status=400)
            capture_milestone_authoritatively(milestone, self.provider_code, payment_id, method=method)
            ev.status = PaymentWebhookEvent.Status.PROCESSED
            ev.processed_at = timezone.now()
            ev.save(update_fields=['status', 'processed_at'])
        elif event_type in ['transfer.settled', 'TRANSFER_SETTLED']:
            tr_id = payload.get('provider_transfer_id')
            VendorTransfer.objects.filter(provider_transfer_id=tr_id).update(
                status=VendorTransfer.Status.SETTLED, settled_at=timezone.now()
            )
            ev.status = PaymentWebhookEvent.Status.PROCESSED
            ev.processed_at = timezone.now()
            ev.save(update_fields=['status', 'processed_at'])
        else:
            ev.status = PaymentWebhookEvent.Status.PROCESSED
            ev.processed_at = timezone.now()
            ev.save(update_fields=['status', 'processed_at'])

        return Response({'status': ev.status, 'event_id': event_id})
