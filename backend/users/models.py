from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Admin"
        CLIENT = "CLIENT", "Client"
        USER = "USER", "User"

    class ThemeColor(models.TextChoices):
        ROSE = "rose", "Rose"
        MINT = "mint", "Mint"
        LAVENDER = "lavender", "Lavender"
        GOLD = "gold", "Gold"
        OCEAN = "ocean", "Ocean"
        RUBY = "ruby", "Ruby"
        EMERALD = "emerald", "Emerald"
        SAPPHIRE = "sapphire", "Sapphire"

    class ThemeFont(models.TextChoices):
        CLASSIC = "classic", "Classic (Serif)"
        MODERN = "modern", "Modern (Sans-Serif)"
        PLAYFUL = "playful", "Playful (Handwriting)"

    class ThemeLook(models.TextChoices):
        ELEGANT = "elegant", "Elegant"
        MINIMAL = "minimal", "Minimal"
        BOLD = "bold", "Bold"

    class BackgroundEffect(models.TextChoices):
        NONE = "none", "None"
        FLOWERS = "flowers", "Flowers"
        RAIN = "rain", "Rain"
        SNOW = "snow", "Snow"
        CONFETTI = "confetti", "Confetti"
        PARTICLES = "particles", "Particles"

    role = models.CharField(max_length=50, choices=Role.choices, default=Role.USER)
    profile_picture = models.ImageField(upload_to='profile_pictures/', null=True, blank=True)
    mobile_number = models.CharField(max_length=20, blank=True, default='')
    is_email_verified = models.BooleanField(default=False)
    is_mobile_verified = models.BooleanField(default=False)
    otp_code_hash = models.CharField(max_length=128, blank=True, default='')
    otp_expires_at = models.DateTimeField(null=True, blank=True)
    mfa_enabled = models.BooleanField(default=False)
    mfa_secret = models.CharField(max_length=64, blank=True, default='')
    consent_marketing = models.BooleanField(default=False)
    consent_analytics = models.BooleanField(default=True)
    session_version = models.PositiveIntegerField(default=1)

    theme_color = models.CharField(max_length=50, choices=ThemeColor.choices, default=ThemeColor.ROSE)
    theme_font = models.CharField(max_length=50, choices=ThemeFont.choices, default=ThemeFont.CLASSIC)
    theme_look = models.CharField(max_length=50, choices=ThemeLook.choices, default=ThemeLook.ELEGANT)
    background_effect = models.CharField(max_length=50, choices=BackgroundEffect.choices, default=BackgroundEffect.NONE)
    is_dark_mode = models.BooleanField(default=False)
    currency = models.CharField(max_length=5, default='$')
    notify_email = models.BooleanField(default=True)
    notify_sms = models.BooleanField(default=False)
    notify_whatsapp = models.BooleanField(default=True)

    class Meta:
        indexes = [
            models.Index(fields=['role'], name='idx_user_role'),
            models.Index(fields=['email'], name='idx_user_email'),
        ]

    def __str__(self):
        return f"{self.username} ({self.role})"


class LoginAttempt(models.Model):
    username = models.CharField(max_length=150, db_index=True)
    ip_address = models.CharField(max_length=64, blank=True, default='')
    failed_count = models.PositiveIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('username', 'ip_address')


class Subscription(models.Model):
    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        APPROVED = 'APPROVED', 'Approved'
        CANCELLED = 'CANCELLED', 'Cancelled'
        EXPIRED = 'EXPIRED', 'Expired'

    client = models.OneToOneField(User, on_delete=models.CASCADE, related_name='subscription', limit_choices_to={'role': 'CLIENT'})
    status = models.CharField(max_length=50, choices=Status.choices, default=Status.PENDING)
    period = models.CharField(max_length=100, help_text="e.g., '1 month', '6 months'")
    expires_at = models.DateTimeField(null=True, blank=True)
    auto_renew = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.client.username} - {self.status}"


class VendorVerification(models.Model):
    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        APPROVED = 'APPROVED', 'Approved'
        REJECTED = 'REJECTED', 'Rejected'

    client = models.OneToOneField(User, on_delete=models.CASCADE, related_name='verification')
    gstin = models.CharField(max_length=15)
    business_reg_doc = models.FileField(upload_to='verifications/', null=True, blank=True)
    id_proof_doc = models.FileField(upload_to='verifications/', null=True, blank=True)
    address_proof_doc = models.FileField(upload_to='verifications/', null=True, blank=True)
    doc_names = models.JSONField(default=list, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    rejection_reason = models.TextField(blank=True, default='')
    submitted_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.client.username} verification ({self.status})"


class VendorBankAccount(models.Model):
    client = models.OneToOneField(User, on_delete=models.CASCADE, related_name='bank_account')
    account_holder = models.CharField(max_length=255)
    account_number = models.CharField(max_length=30)
    ifsc_code = models.CharField(max_length=11)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.client.username} - ****{self.account_number[-4:]}"


class AuditLog(models.Model):
    actor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='audit_logs')
    actor_name = models.CharField(max_length=150, default='system')
    action = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.actor_name}: {self.action[:40]}"
