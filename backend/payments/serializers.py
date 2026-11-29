from rest_framework import serializers
from .models import (
    BookingPaymentPlan,
    CommissionEntry,
    CommissionRule,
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


class PaymentProviderAccountSerializer(serializers.ModelSerializer):
    vendor_name = serializers.CharField(source='vendor.username', read_only=True)
    is_eligible = serializers.BooleanField(read_only=True)

    class Meta:
        model = PaymentProviderAccount
        fields = '__all__'
        read_only_fields = ['vendor', 'provider_account_id', 'onboarding_status', 'capabilities', 'submitted_at', 'approved_at']


class PaymentMilestoneSerializer(serializers.ModelSerializer):
    amount_inr = serializers.SerializerMethodField()
    commission_inr = serializers.SerializerMethodField()
    vendor_share_inr = serializers.SerializerMethodField()

    class Meta:
        model = PaymentMilestone
        fields = '__all__'

    def get_amount_inr(self, obj):
        return round(obj.amount_paise / 100, 2)

    def get_commission_inr(self, obj):
        return round(obj.commission_paise / 100, 2)

    def get_vendor_share_inr(self, obj):
        return round(obj.vendor_share_paise / 100, 2)


class BookingPaymentPlanSerializer(serializers.ModelSerializer):
    milestones = PaymentMilestoneSerializer(many=True, read_only=True)
    total_inr = serializers.SerializerMethodField()

    class Meta:
        model = BookingPaymentPlan
        fields = '__all__'

    def get_total_inr(self, obj):
        return round(obj.total_paise / 100, 2)


class CommissionEntrySerializer(serializers.ModelSerializer):
    event_title = serializers.CharField(source='enquiry.event.title', read_only=True)

    class Meta:
        model = CommissionEntry
        fields = '__all__'


class VendorTransferSerializer(serializers.ModelSerializer):
    event_title = serializers.CharField(source='enquiry.event.title', read_only=True)
    vendor_name = serializers.CharField(source='vendor.username', read_only=True)
    transaction_id = serializers.CharField(source='payment_transaction.transaction_id', read_only=True)
    amount_inr = serializers.SerializerMethodField()

    class Meta:
        model = VendorTransfer
        fields = '__all__'

    def get_amount_inr(self, obj):
        return round(obj.amount_paise / 100, 2)


class RefundAllocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = RefundAllocation
        fields = '__all__'


class RefundRecordSerializer(serializers.ModelSerializer):
    allocation = RefundAllocationSerializer(read_only=True)
    event_title = serializers.CharField(source='enquiry.event.title', read_only=True)
    requested_by_name = serializers.CharField(source='requested_by.username', read_only=True)
    amount_inr = serializers.SerializerMethodField()

    class Meta:
        model = RefundRecord
        fields = '__all__'

    def get_amount_inr(self, obj):
        return round(obj.amount_paise / 100, 2)


class LedgerEntrySerializer(serializers.ModelSerializer):
    account_name = serializers.CharField(source='account.name', read_only=True)
    account_code = serializers.CharField(source='account.code', read_only=True)

    class Meta:
        model = LedgerEntry
        fields = '__all__'


class LedgerTransactionSerializer(serializers.ModelSerializer):
    entries = LedgerEntrySerializer(many=True, read_only=True)

    class Meta:
        model = LedgerTransaction
        fields = '__all__'


class PaymentReconciliationSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentReconciliation
        fields = '__all__'
