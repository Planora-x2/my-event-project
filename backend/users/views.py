from datetime import timedelta
from allauth.socialaccount.providers.google.views import GoogleOAuth2Adapter
from allauth.socialaccount.providers.oauth2.client import OAuth2Client
from dj_rest_auth.registration.views import SocialLoginView, RegisterView
from dj_rest_auth.views import LoginView
from dj_rest_auth.jwt_auth import set_jwt_cookies, unset_jwt_cookies
from django.contrib.auth import get_user_model, authenticate
from django.db.models import Count, Q, Sum
from django.utils import timezone
from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken, BlacklistedToken

from .serializers import (
    CustomUserDetailsSerializer, SubscriptionSerializer,
    VendorVerificationSerializer, VendorBankAccountSerializer, AuditLogSerializer
)
from .models import Subscription, VendorVerification, VendorBankAccount, AuditLog
from .security import (
    get_client_ip, check_login_lockout, record_failed_login, clear_failed_logins,
    generate_totp_secret, verify_totp_code, get_totp_uri,
    generate_otp_code, hash_otp, verify_otp
)
from interactions.models import Notification
from interactions.delivery import dispatch_channel_message

User = get_user_model()


class GoogleLogin(SocialLoginView):
    adapter_class = GoogleOAuth2Adapter
    callback_url = "http://localhost:4200/"
    client_class = OAuth2Client


class CustomLoginView(LoginView):
    throttle_scope = 'login'

    def post(self, request, *args, **kwargs):
        username = (request.data.get('username') or '').strip()
        password = request.data.get('password') or ''
        ip = get_client_ip(request)

        locked, mins = check_login_lockout(username, ip)
        if locked:
            return Response(
                {'error': f'Too many failed login attempts. Try again in {mins} minute(s).'},
                status=status.HTTP_429_TOO_MANY_REQUESTS
            )

        user = authenticate(request=request, username=username, password=password)
        if not user:
            record_failed_login(username, ip)
            return Response({'non_field_errors': ['Unable to log in with provided credentials.']}, status=status.HTTP_400_BAD_REQUEST)

        if user.mfa_enabled:
            mfa_code = (request.data.get('mfa_code') or '').strip()
            if not mfa_code:
                return Response({'mfa_required': True, 'message': 'Enter your 6-digit authenticator code.'}, status=status.HTTP_200_OK)
            if not verify_totp_code(user.mfa_secret, mfa_code):
                record_failed_login(username, ip)
                return Response({'error': 'Invalid MFA code.'}, status=status.HTTP_400_BAD_REQUEST)

        clear_failed_logins(username, ip)
        return super().post(request, *args, **kwargs)


class CustomRegisterView(RegisterView):
    def create(self, request, *args, **kwargs):
        response = super().create(request, *args, **kwargs)
        username = request.data.get('username')
        role = request.data.get('role', 'USER')
        period = request.data.get('subscription_period') or '1 month'
        if username and role == 'CLIENT':
            user = User.objects.filter(username=username).first()
            if user and not hasattr(user, 'subscription'):
                Subscription.objects.create(client=user, period=period, status=Subscription.Status.PENDING)
                admins = User.objects.filter(role='ADMIN')
                Notification.objects.bulk_create([
                    Notification(
                        recipient=admin,
                        message=f"New subscription request from {user.username}.",
                        link="/admin/subscriptions"
                    ) for admin in admins
                ])
        if hasattr(self, 'access_token') and hasattr(self, 'refresh_token'):
            set_jwt_cookies(response, self.access_token, self.refresh_token)
        return response


class IsAdminUser(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and request.user.role == 'ADMIN'


class VerifyContactView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        action_type = request.data.get('action', 'send_otp')
        channel = request.data.get('channel', 'email')
        user = request.user

        if action_type == 'send_otp':
            if channel == 'mobile':
                mobile = (request.data.get('mobile_number') or user.mobile_number or '').strip()
                if not mobile:
                    return Response({'error': 'Mobile number is required.'}, status=400)
                user.mobile_number = mobile
            code = generate_otp_code()
            user.otp_code_hash = hash_otp(code)
            user.otp_expires_at = timezone.now() + timedelta(minutes=10)
            user.save(update_fields=['mobile_number', 'otp_code_hash', 'otp_expires_at'])
            delivery = dispatch_channel_message(
                user,
                'Eternally Yours Verification Code',
                f'Your Eternally Yours verification code is: {code} (valid for 10 minutes).',
                'SMS' if channel == 'mobile' else 'Email'
            )
            return Response({'sent': True, 'channel': channel, 'delivery': delivery})

        if action_type == 'confirm_otp':
            code = request.data.get('code', '')
            if not verify_otp(user, code):
                return Response({'error': 'Invalid or expired verification code.'}, status=400)
            if channel == 'mobile':
                user.is_mobile_verified = True
            else:
                user.is_email_verified = True
            user.otp_code_hash = ''
            user.otp_expires_at = None
            user.save()
            return Response(CustomUserDetailsSerializer(user).data)

        return Response({'error': 'Invalid action.'}, status=400)


class MFASetupView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        action_type = request.data.get('action', 'setup')
        user = request.user

        if action_type == 'setup':
            if not user.mfa_secret:
                user.mfa_secret = generate_totp_secret()
                user.save(update_fields=['mfa_secret'])
            return Response({
                'secret': user.mfa_secret,
                'otpauth_uri': get_totp_uri(user.username, user.mfa_secret),
                'mfa_enabled': user.mfa_enabled
            })

        if action_type == 'enable':
            code = request.data.get('code', '')
            if not verify_totp_code(user.mfa_secret, code):
                return Response({'error': 'Invalid 6-digit authenticator code.'}, status=400)
            user.mfa_enabled = True
            user.save(update_fields=['mfa_enabled'])
            AuditLog.objects.create(actor=user, actor_name=user.username, action='enabled TOTP MFA')
            return Response({'mfa_enabled': True})

        if action_type == 'disable':
            code = request.data.get('code', '')
            if not verify_totp_code(user.mfa_secret, code):
                return Response({'error': 'Invalid 6-digit authenticator code.'}, status=400)
            user.mfa_enabled = False
            user.mfa_secret = ''
            user.save(update_fields=['mfa_enabled', 'mfa_secret'])
            AuditLog.objects.create(actor=user, actor_name=user.username, action='disabled TOTP MFA')
            return Response({'mfa_enabled': False})

        return Response({'error': 'Invalid MFA action.'}, status=400)


class PrivacyDataView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        from events.models import Booking, Enquiry, WeddingCard, PaymentTransaction
        from planning.models import PlanningChecklist, TimelineMilestone, BudgetCategory, Collection
        payload = {
            'profile': CustomUserDetailsSerializer(user).data,
            'enquiries': list(Enquiry.objects.filter(user=user).values('id', 'event_id', 'status', 'event_date', 'quote_amount', 'created_at')),
            'bookings': list(Booking.objects.filter(user=user).values('id', 'event_id', 'status', 'amount', 'event_date', 'created_at')),
            'payments': list(PaymentTransaction.objects.filter(payer=user).values('transaction_id', 'amount', 'kind', 'method', 'status', 'created_at')),
            'checklists': list(PlanningChecklist.objects.filter(user=user).values('id', 'title', 'created_at')),
            'milestones': list(TimelineMilestone.objects.filter(user=user).values('title', 'due_date', 'is_completed')),
            'budgets': list(BudgetCategory.objects.filter(user=user).values('category', 'planned_amount')),
            'collections': list(Collection.objects.filter(user=user).values('title', 'notes', 'palette')),
            'wedding_cards': list(WeddingCard.objects.filter(user=user).values('id', 'bride_name', 'groom_name', 'date')),
        }
        return Response(payload)

    def post(self, request):
        if request.data.get('action') == 'revoke_sessions':
            tokens = OutstandingToken.objects.filter(user=request.user)
            for tok in tokens:
                BlacklistedToken.objects.get_or_create(token=tok)
            request.user.session_version += 1
            request.user.save(update_fields=['session_version'])
            resp = Response({'message': 'All sessions revoked.'})
            unset_jwt_cookies(resp)
            return resp
        return Response({'error': 'Unsupported action.'}, status=400)

    def delete(self, request):
        confirm = (request.data.get('confirm_username') or '').strip()
        if confirm != request.user.username:
            return Response({'error': 'Type your exact username to confirm deletion.'}, status=400)
        tokens = OutstandingToken.objects.filter(user=request.user)
        for tok in tokens:
            BlacklistedToken.objects.get_or_create(token=tok)
        user = request.user
        AuditLog.objects.create(actor=None, actor_name=user.username, action='deleted own account (GDPR/privacy request)')
        user.delete()
        resp = Response({'message': 'Account deleted.'})
        unset_jwt_cookies(resp)
        return resp


class AdminUserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all().order_by('id')
    serializer_class = CustomUserDetailsSerializer
    permission_classes = [IsAdminUser]

    def get_queryset(self):
        qs = User.objects.select_related('subscription', 'verification', 'bank_account').order_by('id')
        role = self.request.query_params.get('role')
        if role and role != 'ALL':
            qs = qs.filter(role=role)
        search = (self.request.query_params.get('search') or '').strip()
        if search:
            qs = qs.filter(Q(username__icontains=search) | Q(email__icontains=search))
        return qs

    def perform_destroy(self, instance):
        AuditLog.objects.create(
            actor=self.request.user,
            actor_name=self.request.user.username,
            action=f"deleted user {instance.username} (id={instance.id})"
        )
        instance.delete()


class AdminOverviewView(APIView):
    """O(1) SQL-aggregated platform overview for 1M+ row scalability."""
    permission_classes = [IsAdminUser]

    def get(self, request):
        from events.models import Event, Booking, PayoutRequest
        from events.serializers import BookingSerializer

        role_counts = {r['role']: r['c'] for r in User.objects.values('role').annotate(c=Count('id'))}
        cat_counts = {c['category']: c['c'] for c in Event.objects.values('category').annotate(c=Count('id'))}
        rev_agg = Booking.objects.exclude(status=Booking.Status.CANCELLED).aggregate(
            total_rev=Sum('amount'),
            total_count=Count('id')
        )
        recent_bookings = Booking.objects.select_related('event', 'user').order_by('-created_at')[:15]
        return Response({
            'total_users': sum(role_counts.values()),
            'roles': {
                'ADMIN': role_counts.get('ADMIN', 0),
                'USER': role_counts.get('USER', 0),
                'CLIENT': role_counts.get('CLIENT', 0),
            },
            'total_listings': sum(cat_counts.values()),
            'categories': cat_counts,
            'total_bookings': rev_agg['total_count'] or 0,
            'booked_revenue': float(rev_agg['total_rev'] or 0),
            'pending_subscriptions': Subscription.objects.filter(status='PENDING').count(),
            'pending_verifications': VendorVerification.objects.filter(status='PENDING').count(),
            'pending_payouts': PayoutRequest.objects.filter(status='REQUESTED').count(),
            'recent_bookings': BookingSerializer(recent_bookings, many=True, context={'request': request}).data,
        })


class SubscriptionViewSet(viewsets.ModelViewSet):
    serializer_class = SubscriptionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.role == 'ADMIN':
            return Subscription.objects.all().order_by('-created_at')
        return Subscription.objects.filter(client=user)

    def perform_create(self, serializer):
        sub = serializer.save(client=self.request.user)
        admins = User.objects.filter(role='ADMIN')
        Notification.objects.bulk_create([
            Notification(
                recipient=admin,
                message=f"New subscription request from {self.request.user.username}.",
                link="/admin/subscriptions"
            ) for admin in admins
        ])

    def perform_update(self, serializer):
        instance = serializer.save()
        if self.request.user.role == 'ADMIN':
            if instance.status == Subscription.Status.APPROVED and not instance.expires_at:
                days = 365 if '12' in instance.period or 'year' in instance.period.lower() else 180 if '6' in instance.period else 30
                instance.expires_at = timezone.now() + timedelta(days=days)
                instance.save(update_fields=['expires_at'])
            AuditLog.objects.create(
                actor=self.request.user,
                actor_name=self.request.user.username,
                action=f"set subscription for {instance.client.username} to {instance.status}"
            )
            Notification.objects.create(
                recipient=instance.client,
                message=f"Your subscription status has been updated to {instance.status}.",
                link="/client-dashboard"
            )

    @action(detail=True, methods=['post'])
    def renew(self, request, pk=None):
        sub = self.get_object()
        sub.period = request.data.get('period') or sub.period
        sub.status = Subscription.Status.PENDING
        sub.save(update_fields=['period', 'status', 'updated_at'])
        return Response(SubscriptionSerializer(sub).data)


class VendorVerificationViewSet(viewsets.ModelViewSet):
    serializer_class = VendorVerificationSerializer
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_queryset(self):
        if self.request.user.role == 'ADMIN':
            return VendorVerification.objects.all().order_by('-submitted_at')
        return VendorVerification.objects.filter(client=self.request.user)

    def create(self, request, *args, **kwargs):
        gstin = (request.data.get('gstin') or '').strip().upper()
        if len(gstin) != 15:
            return Response({'error': 'Enter a valid 15-character GSTIN.'}, status=status.HTTP_400_BAD_REQUEST)
        doc_names = []
        for field in ['business_reg_doc', 'id_proof_doc', 'address_proof_doc']:
            f = request.FILES.get(field)
            if f:
                doc_names.append(f.name)
        raw_names = request.data.get('doc_names')
        if not doc_names and raw_names:
            doc_names = raw_names if isinstance(raw_names, list) else [str(raw_names)]

        ver, _ = VendorVerification.objects.update_or_create(
            client=request.user,
            defaults={
                'gstin': gstin,
                'status': VendorVerification.Status.PENDING,
                'rejection_reason': '',
                'doc_names': doc_names or ['submitted_documents'],
                **({k: request.FILES[k] for k in ['business_reg_doc', 'id_proof_doc', 'address_proof_doc'] if k in request.FILES})
            }
        )
        admins = User.objects.filter(role='ADMIN')
        Notification.objects.bulk_create([
            Notification(
                recipient=admin,
                message=f"{request.user.username} submitted documents for verification.",
                link="/admin/moderation"
            ) for admin in admins
        ])
        return Response(VendorVerificationSerializer(ver).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def approve(self, request, pk=None):
        ver = self.get_object()
        ver.status = VendorVerification.Status.APPROVED
        ver.rejection_reason = ''
        ver.save()
        from events.models import Event
        Event.objects.filter(client=ver.client).update(is_verified=True)
        AuditLog.objects.create(actor=request.user, actor_name=request.user.username, action=f"verified vendor {ver.client.username}")
        Notification.objects.create(recipient=ver.client, message="Your business is verified. Your listings now show the Verified badge.", link="/client-dashboard")
        return Response(VendorVerificationSerializer(ver).data)

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def reject(self, request, pk=None):
        ver = self.get_object()
        reason = request.data.get('reason') or 'GSTIN or documents could not be matched.'
        ver.status = VendorVerification.Status.REJECTED
        ver.rejection_reason = reason
        ver.save()
        AuditLog.objects.create(actor=request.user, actor_name=request.user.username, action=f"rejected verification for {ver.client.username}")
        Notification.objects.create(recipient=ver.client, message=f"Your verification was rejected: {reason}", link="/client-dashboard")
        return Response(VendorVerificationSerializer(ver).data)


class VendorBankAccountViewSet(viewsets.ModelViewSet):
    serializer_class = VendorBankAccountSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return VendorBankAccount.objects.filter(client=self.request.user)

    def create(self, request, *args, **kwargs):
        holder = (request.data.get('account_holder') or '').strip()
        number = (request.data.get('account_number') or '').replace(' ', '')
        ifsc = (request.data.get('ifsc_code') or '').strip().upper()
        if not holder or not number.isdigit() or not (9 <= len(number) <= 18) or len(ifsc) != 11:
            return Response({'error': 'Provide valid account holder, 9–18 digit account number, and 11-char IFSC.'}, status=status.HTTP_400_BAD_REQUEST)
        acct, _ = VendorBankAccount.objects.update_or_create(
            client=request.user,
            defaults={'account_holder': holder, 'account_number': number, 'ifsc_code': ifsc}
        )
        return Response(VendorBankAccountSerializer(acct).data, status=status.HTTP_201_CREATED)


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AuditLog.objects.all()
    serializer_class = AuditLogSerializer
    permission_classes = [IsAdminUser]
