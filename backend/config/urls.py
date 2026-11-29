from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from users.views import (
    GoogleLogin, CustomLoginView, CustomRegisterView, AdminUserViewSet, AdminOverviewView, SubscriptionViewSet,
    VendorVerificationViewSet, VendorBankAccountViewSet, AuditLogViewSet,
    VerifyContactView, MFASetupView, PrivacyDataView
)
from rest_framework.routers import DefaultRouter

admin_router = DefaultRouter()
admin_router.register(r'users', AdminUserViewSet, basename='admin-user')
admin_router.register(r'audit-logs', AuditLogViewSet, basename='admin-audit-log')

users_router = DefaultRouter()
users_router.register(r'subscriptions', SubscriptionViewSet, basename='subscription')
users_router.register(r'verifications', VendorVerificationViewSet, basename='verification')
users_router.register(r'bank-accounts', VendorBankAccountViewSet, basename='bank-account')

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/auth/login/', CustomLoginView.as_view(), name='custom_rest_login'),
    path('api/auth/', include('dj_rest_auth.urls')),
    path('api/auth/registration/', CustomRegisterView.as_view(), name='custom_rest_register'),
    path('api/auth/registration/', include('dj_rest_auth.registration.urls')),
    path('api/auth/google/', GoogleLogin.as_view(), name='google_login'),
    path('api/events/', include('events.urls')),
    path('api/interactions/', include('interactions.urls')),
    path('api/users/verify-contact/', VerifyContactView.as_view(), name='verify_contact'),
    path('api/users/mfa/', MFASetupView.as_view(), name='mfa_setup'),
    path('api/users/privacy/', PrivacyDataView.as_view(), name='privacy_data'),
    path('api/users/', include(users_router.urls)),
    path('api/admin/overview/', AdminOverviewView.as_view(), name='admin_overview'),
    path('api/admin/', include(admin_router.urls)),
    path('api/tours/', include('tours.urls')),
    path('api/planning/', include('planning.urls')),
    path('api/v1/', include('payments.urls')),
]

urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
