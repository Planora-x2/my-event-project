from django.urls import path
from .views import (
    AdminApproveOnboardingView,
    AdminApproveRefundView,
    AdminDisputesMonitorView,
    AdminLedgerView,
    AdminPaymentsMonitorView,
    AdminReconciliationView,
    AuthoritativePaymentStatusView,
    BookingAcceptQuoteView,
    BookingMilestonesView,
    BookingPaymentSummaryView,
    CoupleRefundRequestView,
    MilestoneCheckoutView,
    PaymentReceiptView,
    ProviderWebhookView,
    VendorCommissionSummaryView,
    VendorPaymentAccountView,
    VendorPaymentOnboardingView,
    VendorRefundsView,
    VendorSettlementsView,
    VendorTransactionsView,
)

urlpatterns = [
    # Couple endpoints
    path('bookings/<int:pk>/accept-quote/', BookingAcceptQuoteView.as_view(), name='booking-accept-quote'),
    path('bookings/<int:pk>/payment-summary/', BookingPaymentSummaryView.as_view(), name='booking-payment-summary'),
    path('bookings/<int:pk>/milestones/', BookingMilestonesView.as_view(), name='booking-milestones'),
    path('milestones/<int:pk>/checkout/', MilestoneCheckoutView.as_view(), name='milestone-checkout'),
    path('payments/<int:pk>/status/', AuthoritativePaymentStatusView.as_view(), name='payment-status'),
    path('payments/<int:pk>/receipt/', PaymentReceiptView.as_view(), name='payment-receipt'),
    path('bookings/<int:pk>/refund-requests/', CoupleRefundRequestView.as_view(), name='booking-refund-request'),

    # Vendor endpoints
    path('vendor/payment-onboarding/', VendorPaymentOnboardingView.as_view(), name='vendor-payment-onboarding'),
    path('vendor/payment-account/', VendorPaymentAccountView.as_view(), name='vendor-payment-account'),
    path('vendor/transactions/', VendorTransactionsView.as_view(), name='vendor-transactions'),
    path('vendor/settlements/', VendorSettlementsView.as_view(), name='vendor-settlements'),
    path('vendor/commission-summary/', VendorCommissionSummaryView.as_view(), name='vendor-commission-summary'),
    path('vendor/refunds/', VendorRefundsView.as_view(), name='vendor-refunds'),

    # Admin Finance Operations endpoints
    path('admin/payments/', AdminPaymentsMonitorView.as_view(), name='admin-v1-payments'),
    path('admin/settlements/', VendorSettlementsView.as_view(), name='admin-v1-settlements'),
    path('admin/vendors/<int:pk>/approve-onboarding/', AdminApproveOnboardingView.as_view(), name='admin-approve-onboarding'),
    path('admin/refunds/<int:pk>/approve/', AdminApproveRefundView.as_view(), name='admin-approve-refund'),
    path('admin/reconciliation/', AdminReconciliationView.as_view(), name='admin-reconciliation'),
    path('admin/ledger/', AdminLedgerView.as_view(), name='admin-ledger'),
    path('admin/disputes/', AdminDisputesMonitorView.as_view(), name='admin-disputes'),

    # Signed Provider Webhooks
    path('webhooks/razorpay/', ProviderWebhookView.as_view(provider_code='RAZORPAY_ROUTE'), name='webhook-razorpay'),
    path('webhooks/cashfree/', ProviderWebhookView.as_view(provider_code='CASHFREE_EASY_SPLIT'), name='webhook-cashfree'),
]
