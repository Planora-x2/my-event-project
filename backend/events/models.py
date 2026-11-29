from django.db import models
from django.conf import settings
import uuid


class Venue(models.Model):
    name = models.CharField(max_length=255)
    address = models.TextField()
    country = models.CharField(max_length=100, default='India')
    state = models.CharField(max_length=100, default='Kerala')
    district = models.CharField(max_length=100, blank=True, null=True)
    capacity = models.PositiveIntegerField()
    image = models.ImageField(upload_to='venues/', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Event(models.Model):
    class Category(models.TextChoices):
        WEDDING = 'WEDDING', 'Wedding Ceremony'
        RECEPTION = 'RECEPTION', 'Wedding Reception'
        ENGAGEMENT = 'ENGAGEMENT', 'Engagement Party'
        REHEARSAL = 'REHEARSAL', 'Rehearsal Dinner'
        BRIDAL = 'BRIDAL', 'Bridal Shower'
        PHOTOGRAPHY = 'PHOTOGRAPHY', 'Photography & Videography'
        CATERING = 'CATERING', 'Catering & Food'
        DECORATION = 'DECORATION', 'Floral & Decoration'
        MUSIC = 'MUSIC', 'Music & Entertainment'
        BEAUTY = 'BEAUTY', 'Beauty & Makeup'
        VENUES = 'VENUES', 'Venues & Halls'
        OTHER = 'OTHER', 'Other Celebration'

    title = models.CharField(max_length=255)
    description = models.TextField()
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.WEDDING)
    venue = models.ForeignKey(Venue, on_delete=models.SET_NULL, null=True, related_name='events')
    client = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, limit_choices_to={'role': 'CLIENT'})
    date = models.DateTimeField()
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0.0)
    image = models.ImageField(upload_to='events/', null=True, blank=True)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    coverage_radius = models.PositiveIntegerField(default=20)
    enquiry_count = models.PositiveIntegerField(default=0)
    is_verified = models.BooleanField(default=False)
    is_flagged = models.BooleanField(default=False)
    reply_time_label = models.CharField(max_length=40, default='~3h')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=['category', '-created_at'], name='idx_event_cat_created'),
            models.Index(fields=['client', '-created_at'], name='idx_event_client_created'),
            models.Index(fields=['latitude', 'longitude'], name='idx_event_lat_lng'),
            models.Index(fields=['price'], name='idx_event_price'),
            models.Index(fields=['is_verified', '-created_at'], name='idx_event_verified_created'),
        ]

    def __str__(self):
        return self.title


class Booking(models.Model):
    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        CONFIRMED = 'CONFIRMED', 'Confirmed'
        CANCELLED = 'CANCELLED', 'Cancelled'

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='bookings')
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='bookings')
    tickets = models.PositiveIntegerField(default=1)
    amount = models.DecimalField(max_digits=10, decimal_places=2, default=0.0)
    deposit_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0.0)
    event_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=50, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=['user', '-created_at'], name='idx_booking_user_created'),
            models.Index(fields=['status', '-created_at'], name='idx_booking_status_created'),
            models.Index(fields=['event', 'event_date'], name='idx_booking_event_date'),
        ]

    def __str__(self):
        return f"{self.user.username} - {self.event.title} ({self.status})"


class EventGalleryImage(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='gallery_images')
    image = models.ImageField(upload_to='events/gallery/')
    caption = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"Gallery Image for {self.event.title}"


class Enquiry(models.Model):
    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Inquiry Sent'
        RESPONDED = 'RESPONDED', 'Vendor Responded'
        ACCEPTED = 'ACCEPTED', 'Enquiry Accepted'
        SCHEDULED = 'SCHEDULED', 'Meeting Scheduled'
        QUOTE = 'QUOTE', 'Quote Received'
        CONFIRMED = 'CONFIRMED', 'Booking Confirmed'
        COMPLETED = 'COMPLETED', 'Enquiry Completed'

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='enquiries')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='enquiries')
    name = models.CharField(max_length=255, blank=True, null=True)
    mobile_number = models.CharField(max_length=20, blank=True, null=True)
    event_date = models.DateField(null=True, blank=True)
    package_tier = models.CharField(max_length=30, default='Silver')
    quote_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0.0)
    quote_items = models.JSONField(default=list, blank=True)
    quote_notes = models.TextField(blank=True, default='')
    quote_contract_terms = models.TextField(blank=True, default='20% deposit confirms your event date. Balance due prior to event.')
    quote_tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0.0)
    quote_discount = models.DecimalField(max_digits=10, decimal_places=2, default=0.0)
    quote_valid_until = models.DateField(null=True, blank=True)
    quote_reference = models.CharField(max_length=40, blank=True, default='')

    deposit_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0.0)
    is_paid_full = models.BooleanField(default=False)
    is_cancelled = models.BooleanField(default=False)
    cancelled_by = models.CharField(max_length=20, blank=True, default='')
    cancel_reason = models.CharField(max_length=255, blank=True, default='')
    refund_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0.0)
    reschedule_date = models.DateField(null=True, blank=True)
    reschedule_by = models.CharField(max_length=20, blank=True, default='')
    reschedule_status = models.CharField(max_length=20, blank=True, default='')
    status = models.CharField(max_length=50, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['user', '-created_at'], name='idx_enq_user_created'),
            models.Index(fields=['event', 'status', '-created_at'], name='idx_enq_evt_status'),
            models.Index(fields=['event_date', 'status'], name='idx_enq_date_status'),
        ]

    def __str__(self):
        return f"Enquiry for {self.event.title} by {self.user.username if self.user else 'Unknown User'}"


class PaymentOrder(models.Model):
    class Gateway(models.TextChoices):
        SANDBOX = 'SANDBOX', 'Sandbox'
        RAZORPAY = 'RAZORPAY', 'Razorpay'
        STRIPE = 'STRIPE', 'Stripe'

    class Status(models.TextChoices):
        CREATED = 'CREATED', 'Created'
        PAID = 'PAID', 'Paid'
        FAILED = 'FAILED', 'Failed'

    order_id = models.CharField(max_length=80, unique=True)
    enquiry = models.ForeignKey(Enquiry, on_delete=models.CASCADE, related_name='payment_orders')
    payer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    gateway = models.CharField(max_length=20, choices=Gateway.choices, default=Gateway.SANDBOX)
    kind = models.CharField(max_length=20, default='DEPOSIT')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=10, default='USD')
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.CREATED)
    failure_reason = models.CharField(max_length=255, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class PaymentTransaction(models.Model):
    class Kind(models.TextChoices):
        DEPOSIT = 'DEPOSIT', 'Deposit'
        BALANCE = 'BALANCE', 'Balance'
        FULL = 'FULL', 'Full'
        REFUND = 'REFUND', 'Refund'

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        SUCCEEDED = 'SUCCEEDED', 'Succeeded'
        FAILED = 'FAILED', 'Failed'
        REFUNDED = 'REFUNDED', 'Refunded'

    transaction_id = models.CharField(max_length=32, unique=True)
    enquiry = models.ForeignKey(Enquiry, on_delete=models.SET_NULL, null=True, blank=True, related_name='payments')
    booking = models.ForeignKey(Booking, on_delete=models.SET_NULL, null=True, blank=True, related_name='payments')
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='payments')
    payer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='payments')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    method = models.CharField(max_length=30, default='UPI')
    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.DEPOSIT)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SUCCEEDED)
    gateway_reference = models.CharField(max_length=100, blank=True, default='')
    reason = models.CharField(max_length=255, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['payer', '-created_at'], name='idx_pay_payer_created'),
            models.Index(fields=['event', 'kind', 'status'], name='idx_pay_evt_kind_st'),
        ]

    def __str__(self):
        return f"{self.transaction_id} ({self.kind}: {self.amount})"


class Dispute(models.Model):
    class Status(models.TextChoices):
        OPEN = 'OPEN', 'Open'
        UNDER_REVIEW = 'UNDER_REVIEW', 'Under Review'
        RESOLVED = 'RESOLVED', 'Resolved'
        CLOSED = 'CLOSED', 'Closed'

    enquiry = models.ForeignKey(Enquiry, on_delete=models.CASCADE, related_name='disputes')
    raised_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='disputes_raised')
    reason = models.TextField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN)
    resolution_notes = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']


class PayoutRequest(models.Model):
    class Status(models.TextChoices):
        REQUESTED = 'REQUESTED', 'Requested'
        PAID = 'PAID', 'Paid'
        HELD = 'HELD', 'On Hold'

    vendor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='payout_requests')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.REQUESTED)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.vendor.username} - {self.amount} ({self.status})"


class Invoice(models.Model):
    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, related_name='invoice')
    invoice_number = models.CharField(max_length=40, unique=True)
    gstin = models.CharField(max_length=15, blank=True, default='')
    sac_code = models.CharField(max_length=20, blank=True, default='')
    gst_rate = models.PositiveIntegerField(default=18)
    place_of_supply = models.CharField(max_length=100, default='Kerala')
    taxable_value = models.DecimalField(max_digits=12, decimal_places=2, default=0.0)
    gst_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0.0)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0.0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.invoice_number


class WeddingCard(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='wedding_cards')
    bride_name = models.CharField(max_length=255)
    groom_name = models.CharField(max_length=255)
    date = models.DateTimeField()
    venue = models.ForeignKey(Venue, on_delete=models.SET_NULL, null=True, related_name='wedding_cards')
    template_id = models.CharField(max_length=50, default='Classic Elegance')
    message = models.TextField(blank=True, null=True)

    bride_parents = models.CharField(max_length=255, blank=True, null=True)
    groom_parents = models.CharField(max_length=255, blank=True, null=True)
    bride_address = models.TextField(blank=True, null=True)
    groom_address = models.TextField(blank=True, null=True)

    is_custom_venue = models.BooleanField(default=False)
    custom_venue_name = models.CharField(max_length=255, blank=True, null=True)
    custom_venue_address = models.TextField(blank=True, null=True)
    custom_venue_lat = models.FloatField(blank=True, null=True)
    custom_venue_lng = models.FloatField(blank=True, null=True)

    primary_color = models.CharField(max_length=20, default='#7B5C8E')
    background_color = models.CharField(max_length=20, default='#FFFFFF')
    font_family = models.CharField(max_length=100, default='Cormorant Garamond')
    cover_image = models.ImageField(upload_to='wedding_cards/', null=True, blank=True)
    is_save_the_date = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Wedding Card for {self.bride_name} & {self.groom_name} by {self.user.username}"


def _default_checkin_code():
    return uuid.uuid4().hex[:8].upper()


class RSVP(models.Model):
    class ResponseStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        ATTENDING = 'ATTENDING', 'Attending'
        DECLINED = 'DECLINED', 'Declined'

    wedding_card = models.ForeignKey(WeddingCard, on_delete=models.CASCADE, related_name='rsvps')
    guest_name = models.CharField(max_length=255)
    guest_email = models.EmailField(blank=True, default='')
    side = models.CharField(max_length=20, default='Bride')
    response_status = models.CharField(max_length=20, choices=ResponseStatus.choices, default=ResponseStatus.ATTENDING)
    is_attending = models.BooleanField(default=True)
    guest_count = models.PositiveIntegerField(default=1)
    dietary_restrictions = models.TextField(blank=True, null=True)
    check_in_code = models.CharField(max_length=16, default=_default_checkin_code)
    checked_in = models.BooleanField(default=False)
    checked_in_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"RSVP from {self.guest_name} ({self.response_status})"


class VendorAvailability(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='availabilities')
    date = models.DateField()
    is_booked = models.BooleanField(default=True)
    notes = models.TextField(blank=True, null=True)

    class Meta:
        unique_together = ('event', 'date')
        verbose_name_plural = 'Vendor Availabilities'

    def __str__(self):
        status = "Booked" if self.is_booked else "Available"
        return f"{self.event.title} - {self.date} ({status})"
