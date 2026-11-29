from rest_framework import serializers
from .models import (
    Venue, Event, Booking, EventGalleryImage, Enquiry,
    WeddingCard, RSVP, VendorAvailability,
    PaymentTransaction, PaymentOrder, Dispute, PayoutRequest, Invoice
)
from users.serializers import CustomUserDetailsSerializer


class VenueSerializer(serializers.ModelSerializer):
    class Meta:
        model = Venue
        fields = '__all__'


class EventGalleryImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = EventGalleryImage
        fields = ['id', 'image', 'caption', 'created_at']


class EventSerializer(serializers.ModelSerializer):
    venue_details = VenueSerializer(source='venue', read_only=True)
    gallery_images = EventGalleryImageSerializer(many=True, read_only=True)
    client_details = CustomUserDetailsSerializer(source='client', read_only=True)
    average_rating = serializers.SerializerMethodField()
    rating_count = serializers.SerializerMethodField()
    current_user_rating = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = '__all__'
        read_only_fields = ('client', 'is_verified', 'is_flagged')

    def get_average_rating(self, obj):
        if hasattr(obj, '_avg_rating'):
            return float(obj._avg_rating or 0)
        ratings = obj.ratings.all()
        if ratings:
            return sum(r.stars for r in ratings) / len(ratings)
        return 0

    def get_rating_count(self, obj):
        if hasattr(obj, '_rating_count'):
            return int(obj._rating_count or 0)
        return len(obj.ratings.all())

    def get_current_user_rating(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            for rating in obj.ratings.all():
                if rating.user_id == request.user.id:
                    return rating.stars
        return 0


class InvoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Invoice
        fields = '__all__'
        read_only_fields = ('invoice_number', 'taxable_value', 'gst_amount', 'total_amount', 'created_at', 'updated_at')


class BookingSerializer(serializers.ModelSerializer):
    event_details = EventSerializer(source='event', read_only=True)
    user_details = CustomUserDetailsSerializer(source='user', read_only=True)
    invoice = InvoiceSerializer(read_only=True)

    class Meta:
        model = Booking
        fields = '__all__'
        read_only_fields = ('user', 'status')


class EnquirySerializer(serializers.ModelSerializer):
    event_details = EventSerializer(source='event', read_only=True)
    user_details = CustomUserDetailsSerializer(source='user', read_only=True)

    class Meta:
        model = Enquiry
        fields = '__all__'
        read_only_fields = ('user', 'created_at')


class PaymentTransactionSerializer(serializers.ModelSerializer):
    event_title = serializers.CharField(source='event.title', read_only=True)
    payer_name = serializers.CharField(source='payer.username', read_only=True)

    class Meta:
        model = PaymentTransaction
        fields = '__all__'


class PaymentOrderSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentOrder
        fields = '__all__'


class DisputeSerializer(serializers.ModelSerializer):
    event_title = serializers.CharField(source='enquiry.event.title', read_only=True)
    raised_by_name = serializers.CharField(source='raised_by.username', read_only=True)

    class Meta:
        model = Dispute
        fields = '__all__'
        read_only_fields = ('raised_by', 'status', 'resolution_notes', 'created_at', 'updated_at')


class PayoutRequestSerializer(serializers.ModelSerializer):
    vendor_name = serializers.CharField(source='vendor.username', read_only=True)

    class Meta:
        model = PayoutRequest
        fields = '__all__'
        read_only_fields = ('vendor', 'status', 'created_at', 'updated_at')


class VendorAvailabilitySerializer(serializers.ModelSerializer):
    class Meta:
        model = VendorAvailability
        fields = '__all__'


class RSVPSerializer(serializers.ModelSerializer):
    class Meta:
        model = RSVP
        fields = '__all__'
        read_only_fields = ('wedding_card', 'created_at')


class WeddingCardSerializer(serializers.ModelSerializer):
    venue_details = VenueSerializer(source='venue', read_only=True)
    user_details = CustomUserDetailsSerializer(source='user', read_only=True)
    rsvps = RSVPSerializer(many=True, read_only=True)

    class Meta:
        model = WeddingCard
        fields = '__all__'
        read_only_fields = ('user', 'created_at', 'updated_at')
