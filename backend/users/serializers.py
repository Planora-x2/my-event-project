from rest_framework import serializers
from dj_rest_auth.serializers import UserDetailsSerializer
from dj_rest_auth.registration.serializers import RegisterSerializer
from django.contrib.auth import get_user_model
from .models import Subscription, VendorVerification, VendorBankAccount, AuditLog

User = get_user_model()


class SubscriptionSerializer(serializers.ModelSerializer):
    client_name = serializers.CharField(source='client.username', read_only=True)

    class Meta:
        model = Subscription
        fields = '__all__'
        read_only_fields = ('client', 'status', 'expires_at', 'created_at', 'updated_at')


class VendorVerificationSerializer(serializers.ModelSerializer):
    client_name = serializers.CharField(source='client.username', read_only=True)

    class Meta:
        model = VendorVerification
        fields = '__all__'
        read_only_fields = ('client', 'status', 'rejection_reason', 'submitted_at', 'updated_at')


class VendorBankAccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = VendorBankAccount
        fields = '__all__'
        read_only_fields = ('client', 'updated_at')


class AuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLog
        fields = '__all__'


class CustomUserDetailsSerializer(UserDetailsSerializer):
    subscription = serializers.SerializerMethodField()
    verification = serializers.SerializerMethodField()
    bank_account = serializers.SerializerMethodField()

    class Meta(UserDetailsSerializer.Meta):
        model = User
        fields = UserDetailsSerializer.Meta.fields + (
            'profile_picture', 'role', 'mobile_number',
            'is_email_verified', 'is_mobile_verified', 'mfa_enabled',
            'consent_marketing', 'consent_analytics',
            'theme_color', 'theme_font', 'theme_look',
            'background_effect', 'is_dark_mode', 'currency',
            'notify_email', 'notify_sms', 'notify_whatsapp',
            'subscription', 'verification', 'bank_account'
        )
        read_only_fields = ('role', 'is_email_verified', 'is_mobile_verified', 'mfa_enabled')

    def get_subscription(self, obj):
        if hasattr(obj, 'subscription'):
            return SubscriptionSerializer(obj.subscription).data
        return None

    def get_verification(self, obj):
        if hasattr(obj, 'verification'):
            return VendorVerificationSerializer(obj.verification).data
        return None

    def get_bank_account(self, obj):
        if hasattr(obj, 'bank_account'):
            return VendorBankAccountSerializer(obj.bank_account).data
        return None


class CustomRegisterSerializer(RegisterSerializer):
    role = serializers.ChoiceField(choices=User.Role.choices, default=User.Role.USER)
    subscription_period = serializers.CharField(required=False, allow_blank=True, default='1 month')

    def get_cleaned_data(self):
        data = super().get_cleaned_data()
        data['role'] = self.validated_data.get('role', User.Role.USER)
        data['subscription_period'] = self.validated_data.get('subscription_period', '1 month')
        return data

    def save(self, request):
        user = super().save(request)
        user.role = self.cleaned_data.get('role', User.Role.USER)
        user.save()
        return user
