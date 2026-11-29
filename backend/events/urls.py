from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    VenueViewSet, EventViewSet, BookingViewSet, EnquiryViewSet, WeddingCardViewSet,
    VendorAvailabilityViewSet, PaymentTransactionViewSet, PaymentWebhookView,
    DisputeViewSet, PayoutRequestViewSet, InvoiceViewSet
)

router = DefaultRouter()
router.register(r'venues', VenueViewSet)
router.register(r'events', EventViewSet)
router.register(r'bookings', BookingViewSet, basename='booking')
router.register(r'enquiries', EnquiryViewSet, basename='enquiry')
router.register(r'wedding-cards', WeddingCardViewSet, basename='weddingcard')
router.register(r'availability', VendorAvailabilityViewSet, basename='availability')
router.register(r'payments', PaymentTransactionViewSet, basename='payment')
router.register(r'disputes', DisputeViewSet, basename='dispute')
router.register(r'payouts', PayoutRequestViewSet, basename='payout')
router.register(r'invoices', InvoiceViewSet, basename='invoice')

urlpatterns = [
    path('payments/webhook/', PaymentWebhookView.as_view(), name='payment-webhook'),
    path('', include(router.urls)),
]
