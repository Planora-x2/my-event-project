from datetime import timedelta
from decimal import Decimal
import time
from typing import Dict, List, Optional, Tuple
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from events.models import Booking, Enquiry, PaymentOrder, PaymentTransaction
from interactions.models import Notification
from .models import (
    BookingPaymentPlan,
    CommissionEntry,
    CommissionRule,
    LedgerAccount,
    LedgerEntry,
    LedgerTransaction,
    PaymentMilestone,
    PaymentProviderAccount,
    PaymentReconciliation,
    PaymentWebhookEvent,
    RefundAllocation,
    RefundRecord,
    VendorTransfer,
)
from .providers import get_provider_adapter

DEFAULT_COMMISSION_BPS = 400  # 4.00%


def to_paise(amount) -> int:
    """Convert numeric/Decimal INR amount strictly into integer paise without float inaccuracy."""
    return int((Decimal(str(amount or 0)) * Decimal('100')).quantize(Decimal('1')))


def paise_to_rupees(paise: int) -> float:
    return float((Decimal(int(paise or 0)) / Decimal('100')).quantize(Decimal('0.01')))


def calculate_split_paise(amount_paise: int, rate_bps: int = DEFAULT_COMMISSION_BPS, gateway_fee_bps: int = 0) -> Dict[str, int]:
    """Integer-only commission and vendor share split in paise."""
    gross = max(0, int(amount_paise))
    commission = (gross * int(rate_bps)) // 10000
    gateway_fee = (gross * int(gateway_fee_bps)) // 10000
    gateway_gst = (gateway_fee * 1800) // 10000
    vendor_share = gross - commission - gateway_fee - gateway_gst
    return {
        'gross_paise': gross,
        'commission_paise': commission,
        'gateway_fee_paise': gateway_fee,
        'gateway_gst_paise': gateway_gst,
        'vendor_share_paise': vendor_share,
    }


def _ensure_ledger_accounts() -> Dict[str, LedgerAccount]:
    specs = [
        ('1001', 'Payment Clearing', LedgerAccount.AccountType.PAYMENT_CLEARING),
        ('2001', 'Vendor Payable', LedgerAccount.AccountType.VENDOR_PAYABLE),
        ('4001', 'Platform Commission Receivable', LedgerAccount.AccountType.PLATFORM_COMMISSION),
        ('5001', 'Gateway Processing Fee', LedgerAccount.AccountType.GATEWAY_FEE),
        ('2101', 'Refund Payable', LedgerAccount.AccountType.REFUND_PAYABLE),
        ('1201', 'Vendor Recovery Receivable', LedgerAccount.AccountType.VENDOR_RECEIVABLE),
    ]
    out = {}
    for code, name, acct_type in specs:
        acct, _ = LedgerAccount.objects.get_or_create(
            code=code, defaults={'name': name, 'account_type': acct_type}
        )
        out[acct_type] = acct
    return out


def post_balanced_ledger(
    external_event_ref: str,
    description: str,
    enquiry: Optional[Enquiry],
    lines: List[Tuple[str, str, int, Optional[object]]],
    currency: str = 'INR',
) -> LedgerTransaction:
    """Append-only double-entry ledger poster. Rejects unbalanced entries and duplicates via external_event_ref."""
    existing = LedgerTransaction.objects.filter(external_event_ref=external_event_ref).first()
    if existing:
        return existing

    debits = sum(amt for _, d, amt, _ in lines if d == LedgerEntry.Direction.DEBIT)
    credits = sum(amt for _, d, amt, _ in lines if d == LedgerEntry.Direction.CREDIT)
    if debits <= 0 or debits != credits:
        raise ValueError(f'Unbalanced ledger transaction: debits={debits} credits={credits}')

    accounts = _ensure_ledger_accounts()
    ltx = LedgerTransaction.objects.create(
        external_event_ref=external_event_ref,
        enquiry=enquiry,
        currency=currency,
        description=description[:255],
    )
    LedgerEntry.objects.bulk_create([
        LedgerEntry(
            transaction=ltx,
            account=accounts[acct_type],
            vendor=vendor,
            direction=direction,
            amount_paise=amt,
            currency=currency,
        )
        for acct_type, direction, amt, vendor in lines
        if amt > 0
    ])
    return ltx


def active_commission_bps_for(enquiry: Enquiry) -> int:
    today = timezone.localdate()
    vendor_rule = CommissionRule.objects.filter(
        vendor=enquiry.event.client, is_active=True, effective_from__lte=today
    ).order_by('-effective_from').first()
    if vendor_rule:
        return vendor_rule.rate_bps
    cat_rule = CommissionRule.objects.filter(
        vendor__isnull=True, category__iexact=enquiry.event.category, is_active=True, effective_from__lte=today
    ).order_by('-effective_from').first()
    if cat_rule:
        return cat_rule.rate_bps
    default_rule = CommissionRule.objects.filter(
        vendor__isnull=True, category='', is_active=True, effective_from__lte=today
    ).order_by('-effective_from').first()
    return default_rule.rate_bps if default_rule else DEFAULT_COMMISSION_BPS


def default_cancellation_policy() -> Dict[str, str]:
    return {
        'gt_90_days': '90% refund',
        '31_to_90_days': '70% refund',
        '8_to_30_days': '40% refund',
        'lte_7_days': 'Subject to vendor terms (0%)',
    }


def compute_cancellation_refund_pct(event_date, as_of_date=None) -> Tuple[int, str]:
    if not event_date:
        return 70, 'Standard notice (70% refund)'
    as_of = as_of_date or timezone.localdate()
    days_left = (event_date - as_of).days
    if days_left > 90:
        return 90, 'More than 90 days before event (90%)'
    if days_left >= 31:
        return 70, '31-90 days before event (70%)'
    if days_left >= 8:
        return 40, '8-30 days before event (40%)'
    return 0, '7 days or fewer (Subject to vendor terms)'


@transaction.atomic
def get_or_build_payment_plan(enquiry: Enquiry) -> BookingPaymentPlan:
    """Create or sync payment milestones & commission snapshot (30% Advance / 50% Pre-Wedding / 20% Final)."""
    plan = BookingPaymentPlan.objects.filter(enquiry=enquiry).prefetch_related('milestones').first()
    total_paise = to_paise(enquiry.quote_amount or enquiry.event.price or 0)
    tax_paise = (total_paise * int(to_paise(enquiry.quote_tax_rate or 0) // 100)) // 10000 if enquiry.quote_tax_rate else 0
    discount_paise = to_paise(enquiry.quote_discount or 0)
    bps = active_commission_bps_for(enquiry)

    if plan:
        # Never mutate snapshotted commission once terms were accepted!
        if not plan.terms_accepted_at and plan.total_paise != total_paise and total_paise > 0:
            plan.total_paise = total_paise
            plan.commission_rate_bps = bps
            plan.save(update_fields=['total_paise', 'commission_rate_bps', 'updated_at'])
        return plan

    plan = BookingPaymentPlan.objects.create(
        enquiry=enquiry,
        currency='INR',
        total_paise=total_paise,
        tax_paise=tax_paise,
        discount_paise=discount_paise,
        commission_rate_bps=bps,
        cancellation_policy_snapshot=default_cancellation_policy(),
        status=BookingPaymentPlan.Status.ACCEPTED if enquiry.status in ['CONFIRMED', 'COMPLETED'] else BookingPaymentPlan.Status.QUOTED,
    )

    if total_paise > 0:
        advance_paise = (total_paise * 30) // 100
        pre_wedding_paise = (total_paise * 50) // 100
        final_paise = total_paise - advance_paise - pre_wedding_paise
        ev_date = enquiry.event_date or timezone.localdate() + timedelta(days=90)
        defs = [
            (1, 'Booking advance (30%)', advance_paise, timezone.localdate()),
            (2, 'Before wedding instalment (50%)', pre_wedding_paise, ev_date - timedelta(days=30)),
            (3, 'Final payment (20%)', final_paise, ev_date - timedelta(days=7)),
        ]
        for seq, desc, amt, due in defs:
            if amt > 0:
                sp = calculate_split_paise(amt, bps)
                PaymentMilestone.objects.create(
                    payment_plan=plan,
                    sequence=seq,
                    description=desc,
                    amount_paise=amt,
                    commission_paise=sp['commission_paise'],
                    vendor_share_paise=sp['vendor_share_paise'],
                    due_date=due,
                    status=PaymentMilestone.Status.CAPTURED if enquiry.is_paid_full else PaymentMilestone.Status.PENDING,
                )
    return plan


def check_vendor_payment_eligibility(vendor) -> Tuple[bool, Optional[PaymentProviderAccount], str]:
    acct = PaymentProviderAccount.objects.filter(vendor=vendor).first()
    if not acct:
        return False, None, 'Vendor has not completed payment provider onboarding.'
    if not acct.is_eligible:
        return False, acct, f'Vendor payment account status is {acct.onboarding_status}; payments blocked until APPROVED.'
    return True, acct, ''


@transaction.atomic
def capture_milestone_authoritatively(
    milestone: PaymentMilestone,
    provider: str,
    provider_payment_id: str,
    method: str = 'UPI',
) -> Tuple[PaymentTransaction, VendorTransfer]:
    """Authoritative capture after provider confirmation: updates ledger, commission, vendor transfer & booking."""
    if milestone.status == PaymentMilestone.Status.CAPTURED and milestone.provider_payment_id:
        existing_tx = PaymentTransaction.objects.filter(gateway_reference=milestone.provider_payment_id).first()
        existing_tr = VendorTransfer.objects.filter(payment_transaction=existing_tx).first() if existing_tx else None
        if existing_tx and existing_tr:
            return existing_tx, existing_tr

    plan = milestone.payment_plan
    enq = plan.enquiry
    vendor = enq.event.client
    eligible, acct, _ = check_vendor_payment_eligibility(vendor)
    split = calculate_split_paise(milestone.amount_paise, plan.commission_rate_bps)

    order = PaymentOrder.objects.filter(order_id=milestone.provider_order_id).first()
    if order:
        order.status = PaymentOrder.Status.PAID
        order.save(update_fields=['status', 'updated_at'])

    tx_id = f"PAY{int(time.time() * 1000) % 100000000:08d}"
    ptx = PaymentTransaction.objects.create(
        transaction_id=tx_id,
        enquiry=enq,
        event=enq.event,
        payer=enq.user,
        amount=Decimal(split['gross_paise']) / Decimal('100'),
        method=method,
        kind=PaymentTransaction.Kind.DEPOSIT if milestone.sequence == 1 else PaymentTransaction.Kind.BALANCE,
        status=PaymentTransaction.Status.SUCCEEDED,
        gateway_reference=provider_payment_id,
    )

    CommissionEntry.objects.create(
        enquiry=enq,
        transaction=ptx,
        rate_bps=plan.commission_rate_bps,
        basis_paise=split['gross_paise'],
        commission_paise=split['commission_paise'],
        gateway_fee_paise=split['gateway_fee_paise'],
        gateway_gst_paise=split['gateway_gst_paise'],
        vendor_share_paise=split['vendor_share_paise'],
        status=CommissionEntry.Status.ACCRUED,
    )

    post_balanced_ledger(
        external_event_ref=f"capture:{provider_payment_id or tx_id}",
        description=f"Captured {milestone.description} for {enq.event.title}",
        enquiry=enq,
        lines=[
            (LedgerAccount.AccountType.PAYMENT_CLEARING, LedgerEntry.Direction.CREDIT, split['gross_paise'], None),
            (LedgerAccount.AccountType.VENDOR_PAYABLE, LedgerEntry.Direction.DEBIT, split['vendor_share_paise'], vendor),
            (LedgerAccount.AccountType.PLATFORM_COMMISSION, LedgerEntry.Direction.DEBIT, split['commission_paise'], None),
        ],
        currency=plan.currency,
    )

    tr_status = VendorTransfer.Status.TRANSFER_INITIATED if eligible else VendorTransfer.Status.NOT_ELIGIBLE
    transfer = VendorTransfer.objects.create(
        vendor=vendor,
        enquiry=enq,
        payment_transaction=ptx,
        provider=acct.provider if acct else provider,
        provider_transfer_id=f"tr_{provider_payment_id or tx_id}",
        amount_paise=split['vendor_share_paise'],
        status=tr_status,
        estimated_settlement_date=timezone.localdate() + timedelta(days=2) if eligible else None,
    )

    milestone.status = PaymentMilestone.Status.CAPTURED
    milestone.provider_payment_id = provider_payment_id
    milestone.captured_at = timezone.now()
    milestone.save(update_fields=['status', 'provider_payment_id', 'captured_at'])

    # Update Enquiry / Booking strictly after authoritative confirmation
    enq.deposit_amount = (enq.deposit_amount or Decimal('0')) + Decimal(split['gross_paise']) / Decimal('100')
    if enq.status in [Enquiry.Status.QUOTE, Enquiry.Status.PENDING, Enquiry.Status.RESPONDED, Enquiry.Status.ACCEPTED]:
        enq.status = Enquiry.Status.CONFIRMED
    remaining = plan.milestones.exclude(status=PaymentMilestone.Status.CAPTURED).count()
    if remaining == 0:
        enq.is_paid_full = True
        plan.status = BookingPaymentPlan.Status.COMPLETED
    else:
        plan.status = BookingPaymentPlan.Status.IN_PROGRESS
    plan.save(update_fields=['status', 'updated_at'])
    enq.save(update_fields=['deposit_amount', 'status', 'is_paid_full', 'updated_at'])

    if not Booking.objects.filter(enquiry__id=enq.id).exists() if hasattr(Booking, 'enquiry') else True:
        if not Booking.objects.filter(event=enq.event, user=enq.user, event_date=enq.event_date).exists():
            Booking.objects.create(
                user=enq.user,
                event=enq.event,
                tickets=1,
                amount=enq.quote_amount,
                deposit_amount=enq.deposit_amount,
                event_date=enq.event_date,
                status=Booking.Status.CONFIRMED,
            )

    if enq.user:
        Notification.objects.create(
            recipient=enq.user,
            message=f"Payment confirmed for {enq.event.title} ({milestone.description}). Receipt ready.",
            link='/budget',
        )
    Notification.objects.create(
        recipient=vendor,
        message=f"Received instalment payment for {enq.event.title}. Split transfer status: {tr_status}.",
        link='/vendor/payouts',
    )
    return ptx, transfer


@transaction.atomic
def approve_and_process_refund(refund: RefundRecord, approver) -> RefundRecord:
    """Enforce cap against captured amount, compute proportional commission reversal, post compensating ledger."""
    if refund.status == RefundRecord.Status.PROCESSED:
        return refund

    ptx = refund.payment_transaction
    captured_paise = to_paise(ptx.amount)
    prior_refunded = RefundRecord.objects.filter(
        payment_transaction=ptx, status__in=[RefundRecord.Status.APPROVED, RefundRecord.Status.PROCESSING, RefundRecord.Status.PROCESSED]
    ).exclude(id=refund.id).aggregate(s=Sum('amount_paise'))['s'] or 0

    if refund.amount_paise <= 0 or (prior_refunded + refund.amount_paise) > captured_paise:
        raise ValueError('Refund exceeds captured payment amount.')

    plan = getattr(refund.enquiry, 'payment_plan', None)
    bps = plan.commission_rate_bps if plan else DEFAULT_COMMISSION_BPS
    split = calculate_split_paise(refund.amount_paise, bps)

    transfer = VendorTransfer.objects.filter(payment_transaction=ptx).first()
    already_settled = bool(transfer and transfer.status == VendorTransfer.Status.SETTLED)
    vendor = refund.enquiry.event.client

    adapter = get_provider_adapter(transfer.provider if transfer else 'RAZORPAY_ROUTE')
    prov_resp = adapter.create_refund(ptx.gateway_reference or ptx.transaction_id, refund.amount_paise, {'reason': refund.reason})

    RefundAllocation.objects.update_or_create(
        refund=refund,
        defaults={
            'vendor_amount_paise': 0 if already_settled else split['vendor_share_paise'],
            'platform_commission_paise': split['commission_paise'],
            'fee_adjustment_paise': split['gateway_fee_paise'],
            'vendor_receivable_paise': split['vendor_share_paise'] if already_settled else 0,
        }
    )

    debit_account = LedgerAccount.AccountType.VENDOR_RECEIVABLE if already_settled else LedgerAccount.AccountType.VENDOR_PAYABLE
    post_balanced_ledger(
        external_event_ref=f"refund:{refund.id}",
        description=f"Refund for {refund.enquiry.event.title}: {refund.reason}",
        enquiry=refund.enquiry,
        lines=[
            (LedgerAccount.AccountType.REFUND_PAYABLE, LedgerEntry.Direction.CREDIT, refund.amount_paise, None),
            (debit_account, LedgerEntry.Direction.DEBIT, split['vendor_share_paise'], vendor),
            (LedgerAccount.AccountType.PLATFORM_COMMISSION, LedgerEntry.Direction.DEBIT, split['commission_paise'], None),
        ],
    )

    if transfer and not already_settled:
        transfer.status = VendorTransfer.Status.REVERSED
        transfer.save(update_fields=['status', 'updated_at'])

    refund.approved_by = approver
    refund.provider_refund_id = prov_resp['provider_refund_id']
    refund.status = RefundRecord.Status.PROCESSED
    refund.save(update_fields=['approved_by', 'provider_refund_id', 'status', 'updated_at'])

    PaymentTransaction.objects.create(
        transaction_id=f"RFD{int(time.time() * 1000) % 100000000:08d}",
        enquiry=refund.enquiry,
        event=refund.enquiry.event,
        payer=ptx.payer,
        amount=Decimal(refund.amount_paise) / Decimal('100'),
        method=ptx.method,
        kind=PaymentTransaction.Kind.REFUND,
        status=PaymentTransaction.Status.REFUNDED,
        gateway_reference=refund.provider_refund_id,
        reason=refund.reason,
    )
    return refund


def run_reconciliation(provider: str = 'RAZORPAY_ROUTE') -> PaymentReconciliation:
    """Compare succeeded payments, vendor transfers, and double-entry ledger balance to detect exceptions."""
    today = timezone.localdate()
    start = today - timedelta(days=30)
    captured = PaymentTransaction.objects.filter(
        status=PaymentTransaction.Status.SUCCEEDED
    ).exclude(kind=PaymentTransaction.Kind.REFUND)

    exceptions: List[Dict[str, str]] = []
    diff_paise = 0

    for ptx in captured[:500]:
        tr = VendorTransfer.objects.filter(payment_transaction=ptx).first()
        if not tr:
            exceptions.append({
                'type': 'MISSING_TRANSFER',
                'transaction_id': ptx.transaction_id,
                'detail': 'Captured payment has no VendorTransfer record.',
            })
        elif tr.status == VendorTransfer.Status.NOT_ELIGIBLE:
            exceptions.append({
                'type': 'VENDOR_NOT_ELIGIBLE',
                'transaction_id': ptx.transaction_id,
                'detail': 'Payment received while vendor provider onboarding not APPROVED.',
            })

    debits = LedgerEntry.objects.filter(direction=LedgerEntry.Direction.DEBIT).aggregate(s=Sum('amount_paise'))['s'] or 0
    credits = LedgerEntry.objects.filter(direction=LedgerEntry.Direction.CREDIT).aggregate(s=Sum('amount_paise'))['s'] or 0
    if debits != credits:
        diff_paise = abs(debits - credits)
        exceptions.append({
            'type': 'LEDGER_IMBALANCE',
            'transaction_id': 'GLOBAL',
            'detail': f'Debits ({debits}) != Credits ({credits}).',
        })

    return PaymentReconciliation.objects.create(
        provider=provider,
        statement_reference=f"RECON-{today.isoformat()}",
        period_start=start,
        period_end=today,
        checked_transactions=captured.count(),
        difference_paise=diff_paise,
        exceptions=exceptions,
        status=PaymentReconciliation.Status.EXCEPTIONS_FOUND if exceptions else PaymentReconciliation.Status.MATCHED,
    )
