from django.conf import settings
from django.db import models
from django.utils import timezone
from events.models import Enquiry, PaymentTransaction


class PaymentProviderAccount(models.Model):
    class Provider(models.TextChoices):
        RAZORPAY_ROUTE = 'RAZORPAY_ROUTE', 'Razorpay Route'
        CASHFREE_EASY_SPLIT = 'CASHFREE_EASY_SPLIT', 'Cashfree Easy Split'

    class OnboardingStatus(models.TextChoices):
        NOT_STARTED = 'NOT_STARTED', 'Not Started'
        SUBMITTED = 'SUBMITTED', 'Submitted'
        PENDING_REVIEW = 'PENDING_REVIEW', 'Pending Provider Review'
        ACTION_REQUIRED = 'ACTION_REQUIRED', 'Action Required'
        APPROVED = 'APPROVED', 'Approved'
        RESTRICTED = 'RESTRICTED', 'Restricted'
        REJECTED = 'REJECTED', 'Rejected'

    vendor = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='provider_account')
    provider = models.CharField(max_length=32, choices=Provider.choices, default=Provider.RAZORPAY_ROUTE)
    provider_account_id = models.CharField(max_length=120, blank=True, default='')
    business_name = models.CharField(max_length=255, blank=True, default='')
    pan_masked = models.CharField(max_length=16, blank=True, default='')
    gstin = models.CharField(max_length=15, blank=True, default='')
    onboarding_status = models.CharField(
        max_length=24, choices=OnboardingStatus.choices, default=OnboardingStatus.NOT_STARTED
    )
    capabilities = models.JSONField(default=dict, blank=True)
    settlement_schedule_label = models.CharField(max_length=80, default='Provider T+2 working days')
    review_notes = models.TextField(blank=True, default='')
    submitted_at = models.DateTimeField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['provider', 'onboarding_status'], name='idx_prov_acct_status'),
        ]

    @property
    def is_eligible(self) -> bool:
        return self.onboarding_status == self.OnboardingStatus.APPROVED

    def __str__(self):
        return f"{self.vendor.username} - {self.provider} ({self.onboarding_status})"


class CommissionRule(models.Model):
    class Basis(models.TextChoices):
        PRE_TAX = 'PRE_TAX', 'Pre-Tax Service Value'
        TOTAL = 'TOTAL', 'Total Payable Value'

    vendor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True, related_name='commission_rules')
    category = models.CharField(max_length=60, blank=True, default='')
    rate_bps = models.PositiveIntegerField(default=400)  # 400 bps = 4.00%
    basis = models.CharField(max_length=20, choices=Basis.choices, default=Basis.PRE_TAX)
    is_active = models.BooleanField(default=True)
    effective_from = models.DateField(default=timezone.localdate)
    effective_until = models.DateField(null=True, blank=True)

    def __str__(self):
        return f"Commission {self.rate_bps / 100:.2f}% ({self.category or 'Default'})"


class BookingPaymentPlan(models.Model):
    class Status(models.TextChoices):
        QUOTED = 'QUOTED', 'Quoted'
        ACCEPTED = 'ACCEPTED', 'Accepted'
        IN_PROGRESS = 'IN_PROGRESS', 'Instalments In Progress'
        COMPLETED = 'COMPLETED', 'Fully Paid'
        CANCELLED = 'CANCELLED', 'Cancelled'

    enquiry = models.OneToOneField(Enquiry, on_delete=models.CASCADE, related_name='payment_plan')
    currency = models.CharField(max_length=10, default='INR')
    total_paise = models.BigIntegerField(default=0)
    tax_paise = models.BigIntegerField(default=0)
    discount_paise = models.BigIntegerField(default=0)
    commission_rate_bps = models.PositiveIntegerField(default=400)  # Snapshotted 4%
    cancellation_policy_snapshot = models.JSONField(default=dict, blank=True)
    terms_accepted_at = models.DateTimeField(null=True, blank=True)
    accepted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.QUOTED)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class PaymentMilestone(models.Model):
    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        PROCESSING = 'PROCESSING', 'Payment Processing'
        CAPTURED = 'CAPTURED', 'Captured'
        FAILED = 'FAILED', 'Failed'
        REFUNDED = 'REFUNDED', 'Refunded'

    payment_plan = models.ForeignKey(BookingPaymentPlan, on_delete=models.CASCADE, related_name='milestones')
    sequence = models.PositiveIntegerField(default=1)
    description = models.CharField(max_length=120)
    amount_paise = models.BigIntegerField()
    commission_paise = models.BigIntegerField(default=0)
    vendor_share_paise = models.BigIntegerField(default=0)
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    idempotency_key = models.CharField(max_length=80, blank=True, default='')
    provider_order_id = models.CharField(max_length=100, blank=True, default='')
    provider_payment_id = models.CharField(max_length=100, blank=True, default='')
    captured_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['sequence', 'id']


class CommissionEntry(models.Model):
    class Status(models.TextChoices):
        ACCRUED = 'ACCRUED', 'Accrued'
        REVERSED = 'REVERSED', 'Reversed'

    enquiry = models.ForeignKey(Enquiry, on_delete=models.CASCADE, related_name='commission_entries')
    transaction = models.ForeignKey(PaymentTransaction, on_delete=models.CASCADE, related_name='commission_entries')
    rate_bps = models.PositiveIntegerField(default=400)
    basis_paise = models.BigIntegerField()
    commission_paise = models.BigIntegerField()
    gateway_fee_paise = models.BigIntegerField(default=0)
    gateway_gst_paise = models.BigIntegerField(default=0)
    vendor_share_paise = models.BigIntegerField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACCRUED)
    created_at = models.DateTimeField(auto_now_add=True)


class VendorTransfer(models.Model):
    class Status(models.TextChoices):
        NOT_ELIGIBLE = 'NOT_ELIGIBLE', 'Not Eligible'
        PENDING = 'PENDING', 'Pending'
        TRANSFER_INITIATED = 'TRANSFER_INITIATED', 'Transfer Initiated'
        TRANSFER_PROCESSED = 'TRANSFER_PROCESSED', 'Transfer Processed'
        SETTLED = 'SETTLED', 'Settled'
        FAILED = 'FAILED', 'Failed'
        REVERSED = 'REVERSED', 'Reversed'
        ON_HOLD = 'ON_HOLD', 'On Hold'

    vendor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='vendor_transfers')
    enquiry = models.ForeignKey(Enquiry, on_delete=models.CASCADE, related_name='vendor_transfers')
    payment_transaction = models.ForeignKey(PaymentTransaction, on_delete=models.CASCADE, related_name='vendor_transfers')
    provider = models.CharField(max_length=32, default='RAZORPAY_ROUTE')
    provider_transfer_id = models.CharField(max_length=120, blank=True, default='')
    amount_paise = models.BigIntegerField()
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.PENDING)
    estimated_settlement_date = models.DateField(null=True, blank=True)
    settled_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['vendor', 'status', '-created_at'], name='idx_vtransfer_vendor_st'),
        ]


class RefundRecord(models.Model):
    class Status(models.TextChoices):
        REQUESTED = 'REQUESTED', 'Requested'
        APPROVED = 'APPROVED', 'Approved'
        PROCESSING = 'PROCESSING', 'Processing'
        PROCESSED = 'PROCESSED', 'Processed'
        FAILED = 'FAILED', 'Failed'

    enquiry = models.ForeignKey(Enquiry, on_delete=models.CASCADE, related_name='refund_records')
    payment_transaction = models.ForeignKey(PaymentTransaction, on_delete=models.CASCADE, related_name='refund_records')
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='refunds_requested')
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='refunds_approved')
    amount_paise = models.BigIntegerField()
    reason = models.CharField(max_length=255)
    policy_tier_label = models.CharField(max_length=80, blank=True, default='')
    provider_refund_id = models.CharField(max_length=120, blank=True, default='')
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.REQUESTED)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']


class RefundAllocation(models.Model):
    refund = models.OneToOneField(RefundRecord, on_delete=models.CASCADE, related_name='allocation')
    vendor_amount_paise = models.BigIntegerField(default=0)
    platform_commission_paise = models.BigIntegerField(default=0)
    fee_adjustment_paise = models.BigIntegerField(default=0)
    vendor_receivable_paise = models.BigIntegerField(default=0)


class LedgerAccount(models.Model):
    class AccountType(models.TextChoices):
        PAYMENT_CLEARING = 'PAYMENT_CLEARING', 'Payment Clearing'
        VENDOR_PAYABLE = 'VENDOR_PAYABLE', 'Vendor Payable'
        PLATFORM_COMMISSION = 'PLATFORM_COMMISSION', 'Platform Commission Receivable'
        GATEWAY_FEE = 'GATEWAY_FEE', 'Gateway Processing Fee'
        REFUND_PAYABLE = 'REFUND_PAYABLE', 'Refund Payable'
        VENDOR_RECEIVABLE = 'VENDOR_RECEIVABLE', 'Vendor Recovery Receivable'

    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=120)
    account_type = models.CharField(max_length=32, choices=AccountType.choices)

    def __str__(self):
        return f"{self.code} ({self.name})"


class LedgerTransaction(models.Model):
    external_event_ref = models.CharField(max_length=120, unique=True)
    enquiry = models.ForeignKey(Enquiry, on_delete=models.SET_NULL, null=True, blank=True, related_name='ledger_transactions')
    currency = models.CharField(max_length=10, default='INR')
    description = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']


class LedgerEntry(models.Model):
    class Direction(models.TextChoices):
        DEBIT = 'DEBIT', 'Debit'
        CREDIT = 'CREDIT', 'Credit'

    transaction = models.ForeignKey(LedgerTransaction, on_delete=models.CASCADE, related_name='entries')
    account = models.ForeignKey(LedgerAccount, on_delete=models.PROTECT, related_name='entries')
    vendor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    direction = models.CharField(max_length=10, choices=Direction.choices)
    amount_paise = models.BigIntegerField()
    currency = models.CharField(max_length=10, default='INR')
    created_at = models.DateTimeField(auto_now_add=True)


class PaymentWebhookEvent(models.Model):
    class Status(models.TextChoices):
        RECEIVED = 'RECEIVED', 'Received'
        PROCESSED = 'PROCESSED', 'Processed'
        IGNORED_DUPLICATE = 'IGNORED_DUPLICATE', 'Duplicate Ignored'
        REJECTED = 'REJECTED', 'Signature Invalid'
        FAILED = 'FAILED', 'Failed'

    provider = models.CharField(max_length=32)
    provider_event_id = models.CharField(max_length=140, unique=True)
    event_type = models.CharField(max_length=80)
    signature_valid = models.BooleanField(default=False)
    payload = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.RECEIVED)
    processed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class PaymentReconciliation(models.Model):
    class Status(models.TextChoices):
        MATCHED = 'MATCHED', 'Matched'
        EXCEPTIONS_FOUND = 'EXCEPTIONS_FOUND', 'Exceptions Found'

    provider = models.CharField(max_length=32, default='RAZORPAY_ROUTE')
    statement_reference = models.CharField(max_length=120)
    period_start = models.DateField()
    period_end = models.DateField()
    checked_transactions = models.PositiveIntegerField(default=0)
    difference_paise = models.BigIntegerField(default=0)
    exceptions = models.JSONField(default=list, blank=True)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.MATCHED)
    created_at = models.DateTimeField(auto_now_add=True)
