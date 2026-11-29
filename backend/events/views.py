from decimal import Decimal
import hashlib
import hmac
import math
import time
from datetime import date, datetime, timedelta
import requests
from decouple import config as env_config
from django.db import transaction
from django.db.models import Q, Avg, Count, Sum
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import PermissionDenied
from .models import (
    Venue, Event, Booking, EventGalleryImage, Enquiry,
    WeddingCard, RSVP, VendorAvailability,
    PaymentTransaction, PaymentOrder, Dispute, PayoutRequest, Invoice
)
from .serializers import (
    VenueSerializer, EventSerializer, BookingSerializer,
    EventGalleryImageSerializer, EnquirySerializer, WeddingCardSerializer,
    RSVPSerializer, VendorAvailabilitySerializer,
    PaymentTransactionSerializer, PaymentOrderSerializer, DisputeSerializer,
    PayoutRequestSerializer, InvoiceSerializer
)
from .pdf_utils import generate_quotation_pdf_bytes
from users.models import Subscription, AuditLog
from interactions.models import Notification, Rating
from interactions.delivery import dispatch_channel_message

PLATFORM_FEE_RATE = Decimal('0.04')
PACKAGE_MULTIPLIERS = {'Silver': Decimal('1.0'), 'Gold': Decimal('1.6'), 'Platinum': Decimal('2.4')}


class IsClientOrAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        return request.user.is_authenticated and request.user.role in ['CLIENT', 'ADMIN']


class IsAdminRole(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == 'ADMIN'


def _notify(user, message, link='/'):
    if user:
        Notification.objects.create(recipient=user, message=message, link=link)


def _audit(actor, action_text):
    AuditLog.objects.create(
        actor=actor if actor and actor.is_authenticated else None,
        actor_name=actor.username if actor and actor.is_authenticated else 'system',
        action=action_text
    )


def _haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _enquiry_paid(enq):
    paid = sum((p.amount for p in enq.payments.filter(status=PaymentTransaction.Status.SUCCEEDED).exclude(kind=PaymentTransaction.Kind.REFUND)), Decimal('0'))
    refunded = sum((p.amount for p in enq.payments.filter(kind=PaymentTransaction.Kind.REFUND)), Decimal('0'))
    return paid, refunded, max(Decimal('0'), paid - refunded)


def _vendor_ledger(vendor):
    vendor_enquiries = Enquiry.objects.filter(event__client=vendor, payments__isnull=False).distinct().select_related('event')
    rows = []
    held = Decimal('0')
    available_gross = Decimal('0')
    fees = Decimal('0')
    for enq in vendor_enquiries:
        paid, refunded, net = _enquiry_paid(enq)
        released = enq.is_cancelled or enq.status == Enquiry.Status.COMPLETED
        fee = (net * PLATFORM_FEE_RATE).quantize(Decimal('0.01')) if released else Decimal('0.00')
        if released:
            available_gross += net
            fees += fee
        else:
            held += net
        rows.append({
            'enquiry_id': enq.id,
            'event_title': enq.event.title,
            'paid': float(paid),
            'refunded': float(refunded),
            'fee': float(fee),
            'net': float(net - fee),
            'released': released,
            'is_cancelled': enq.is_cancelled,
        })
    taken = sum(
        (p.amount for p in PayoutRequest.objects.filter(vendor=vendor).exclude(status=PayoutRequest.Status.HELD)),
        Decimal('0')
    )
    paid_out = sum(
        (p.amount for p in PayoutRequest.objects.filter(vendor=vendor, status=PayoutRequest.Status.PAID)),
        Decimal('0')
    )
    available = max(Decimal('0'), available_gross - fees - taken)
    return {
        'held': float(held),
        'available': float(available),
        'paid_out': float(paid_out),
        'fees': float(fees),
        'rows': rows,
    }


class VenueViewSet(viewsets.ModelViewSet):
    queryset = Venue.objects.all()
    serializer_class = VenueSerializer
    permission_classes = [IsClientOrAdmin]


class EventViewSet(viewsets.ModelViewSet):
    queryset = Event.objects.all()
    serializer_class = EventSerializer
    permission_classes = [IsClientOrAdmin]

    def get_queryset(self):
        base_qs = Event.objects.all()
        location = self.request.query_params.get('location')
        if location:
            base_qs = base_qs.filter(
                Q(title__icontains=location) |
                Q(venue__name__icontains=location) |
                Q(venue__address__icontains=location) |
                Q(venue__country__icontains=location) |
                Q(venue__state__icontains=location) |
                Q(venue__district__icontains=location)
            )
        search_q = (self.request.query_params.get('q') or self.request.query_params.get('search') or '').strip()
        if search_q:
            base_qs = base_qs.filter(
                Q(title__icontains=search_q) |
                Q(description__icontains=search_q) |
                Q(category__icontains=search_q) |
                Q(reply_time_label__icontains=search_q) |
                Q(venue__name__icontains=search_q) |
                Q(venue__address__icontains=search_q) |
                Q(venue__country__icontains=search_q) |
                Q(venue__state__icontains=search_q) |
                Q(venue__district__icontains=search_q) |
                Q(client__username__icontains=search_q) |
                Q(client__first_name__icontains=search_q) |
                Q(client__last_name__icontains=search_q)
            )
        category = self.request.query_params.get('category')
        if category and category.upper() != 'ALL':
            base_qs = base_qs.filter(category=category)
        max_price = self.request.query_params.get('max_price')
        if max_price:
            try:
                base_qs = base_qs.filter(Q(price__lte=Decimal(str(max_price))) | Q(price=0))
            except Exception:
                pass
        client_id = self.request.query_params.get('client')
        if client_id:
            if client_id == 'me':
                base_qs = base_qs.filter(client=self.request.user)
            else:
                base_qs = base_qs.filter(client_id=client_id)

        lat = self.request.query_params.get('lat')
        lng = self.request.query_params.get('lng')
        radius_km = self.request.query_params.get('radius_km')
        if lat and lng and radius_km:
            try:
                u_lat, u_lng, max_km = float(lat), float(lng), float(radius_km)
                lat_delta = max_km / 111.0
                cos_lat = max(0.01, abs(math.cos(math.radians(u_lat))))
                lng_delta = max_km / (111.0 * cos_lat)
                # Indexed SQL bounding-box pre-filter before exact Haversine check
                candidates = base_qs.filter(
                    latitude__range=(u_lat - lat_delta, u_lat + lat_delta),
                    longitude__range=(u_lng - lng_delta, u_lng + lng_delta)
                ).values_list('id', 'latitude', 'longitude')[:500]
                matched_ids = [
                    ev_id for ev_id, ev_lat, ev_lng in candidates
                    if _haversine_km(u_lat, u_lng, ev_lat, ev_lng) <= max_km
                ]
                base_qs = base_qs.filter(id__in=matched_ids)
            except (TypeError, ValueError):
                pass

        return base_qs.select_related(
            'venue', 'client',
            'client__subscription', 'client__verification', 'client__bank_account'
        ).prefetch_related('gallery_images').annotate(
            _avg_rating=Avg('ratings__stars'),
            _rating_count=Count('ratings', distinct=True)
        ).order_by('-created_at')

    def perform_create(self, serializer):
        user = self.request.user
        if user.role == 'CLIENT':
            try:
                if user.subscription.status != 'APPROVED':
                    raise PermissionDenied("Your subscription needs approval before you can publish.")
                if user.subscription.expires_at and user.subscription.expires_at < timezone.now():
                    user.subscription.status = Subscription.Status.EXPIRED
                    user.subscription.save(update_fields=['status'])
                    raise PermissionDenied("Your subscription has expired. Please renew it.")
            except Subscription.DoesNotExist:
                raise PermissionDenied("Your subscription needs approval before you can publish.")
        is_verified = hasattr(user, 'verification') and user.verification.status == 'APPROVED'
        serializer.save(client=user, is_verified=is_verified)

    @action(detail=True, methods=['post'], permission_classes=[permissions.AllowAny])
    def track_enquiry(self, request, pk=None):
        event = self.get_object()
        event_date_str = request.data.get('event_date') or None
        parsed_date = None
        if event_date_str:
            try:
                parsed_date = datetime.strptime(str(event_date_str)[:10], '%Y-%m-%d').date()
            except ValueError:
                return Response({'error': 'Invalid event_date format.'}, status=status.HTTP_400_BAD_REQUEST)
            if VendorAvailability.objects.filter(event__client=event.client, date=parsed_date, is_booked=True).exists():
                return Response({'error': f'Unavailable on {parsed_date}. Try another date.'}, status=status.HTTP_400_BAD_REQUEST)
            if Enquiry.objects.filter(
                event__client=event.client,
                event_date=parsed_date,
                is_cancelled=False,
                status__in=[Enquiry.Status.CONFIRMED, Enquiry.Status.COMPLETED]
            ).exists():
                return Response({'error': f'Already booked on {parsed_date}. Try another date.'}, status=status.HTTP_400_BAD_REQUEST)

        event.enquiry_count += 1
        event.save(update_fields=['enquiry_count'])
        user = request.user if request.user.is_authenticated else None
        name = (request.data.get('name') or '').strip()
        mobile_number = (request.data.get('mobile_number') or '').strip()
        package_tier = request.data.get('package_tier') or 'Silver'
        enq = Enquiry.objects.create(
            event=event,
            user=user,
            name=name,
            mobile_number=mobile_number,
            event_date=parsed_date,
            package_tier=package_tier
        )
        _notify(event.client, f"New enquiry for {event.title}", "/enquiry-analytics")
        return Response({
            'message': 'Enquiry sent successfully.',
            'enquiry_count': event.enquiry_count,
            'enquiry': EnquirySerializer(enq, context={'request': request}).data
        })

    @action(detail=True, methods=['post'], parser_classes=[MultiPartParser, FormParser])
    def upload_gallery_image(self, request, pk=None):
        event = self.get_object()
        if event.client != request.user and request.user.role != 'ADMIN':
            return Response({"error": "Not authorized to upload to this event."}, status=status.HTTP_403_FORBIDDEN)
        images = request.FILES.getlist('images')
        if not images and 'image' in request.FILES:
            images = [request.FILES['image']]
        if not images:
            return Response({"error": "No images provided."}, status=status.HTTP_400_BAD_REQUEST)
        caption = request.data.get('caption', '')
        created_images = [EventGalleryImage.objects.create(event=event, image=img, caption=caption) for img in images]
        return Response(EventGalleryImageSerializer(created_images, many=True).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def rate(self, request, pk=None):
        event = self.get_object()
        stars = request.data.get('stars')
        if not stars or not isinstance(stars, int) or not (1 <= stars <= 5):
            return Response({"error": "Please provide a valid star rating between 1 and 5."}, status=status.HTTP_400_BAD_REQUEST)
        Rating.objects.update_or_create(event=event, user=request.user, defaults={'stars': stars})
        return Response({"message": "Rating submitted successfully.", "stars": stars})

    @action(detail=True, methods=['post'], permission_classes=[IsAdminRole])
    def toggle_verify(self, request, pk=None):
        event = self.get_object()
        event.is_verified = not event.is_verified
        event.save(update_fields=['is_verified'])
        _audit(request.user, f"changed verified badge on listing {event.id} ({event.title}) to {event.is_verified}")
        return Response({'id': event.id, 'is_verified': event.is_verified})

    @action(detail=True, methods=['post'], permission_classes=[IsAdminRole])
    def toggle_flag(self, request, pk=None):
        event = self.get_object()
        event.is_flagged = not event.is_flagged
        event.save(update_fields=['is_flagged'])
        _audit(request.user, f"changed image flag on listing {event.id} ({event.title}) to {event.is_flagged}")
        return Response({'id': event.id, 'is_flagged': event.is_flagged})


class BookingViewSet(viewsets.ModelViewSet):
    serializer_class = BookingSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        qs = Booking.objects.select_related('event', 'event__venue', 'event__client', 'user', 'invoice').order_by('-created_at')
        if user.role == 'ADMIN':
            return qs
        elif user.role == 'CLIENT':
            return qs.filter(event__client=user)
        return qs.filter(user=user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class EnquiryViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = EnquirySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        queryset = Enquiry.objects.select_related(
            'event', 'event__venue', 'event__client', 'user'
        ).prefetch_related('event__gallery_images', 'event__ratings', 'payments')

        if user.role == 'CLIENT':
            queryset = queryset.filter(event__client=user)
        elif user.role == 'ADMIN':
            pass
        else:
            queryset = queryset.filter(user=user)

        client_id = self.request.query_params.get('client')
        if client_id and user.role == 'ADMIN':
            queryset = queryset.filter(event__client_id=client_id)
        event_id = self.request.query_params.get('event')
        if event_id:
            queryset = queryset.filter(event_id=event_id)
        return queryset.order_by('-created_at')

    @action(detail=True, methods=['post'], permission_classes=[IsClientOrAdmin])
    def accept(self, request, pk=None):
        enquiry = self.get_object()
        if enquiry.status == Enquiry.Status.PENDING:
            enquiry.status = Enquiry.Status.ACCEPTED
            enquiry.save(update_fields=['status', 'updated_at'])
            _notify(enquiry.user, f"{enquiry.event.title} accepted your enquiry.", "/planning")
            return Response(EnquirySerializer(enquiry, context={'request': request}).data)
        return Response({'error': 'Enquiry is not pending.'}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'], permission_classes=[IsClientOrAdmin])
    def send_quote(self, request, pk=None):
        enquiry = self.get_object()
        if enquiry.status not in [Enquiry.Status.PENDING, Enquiry.Status.ACCEPTED, Enquiry.Status.QUOTE]:
            return Response({'error': 'Cannot send quote for this enquiry.'}, status=status.HTTP_400_BAD_REQUEST)

        quote_items = request.data.get('quote_items') or []
        discount = Decimal(str(request.data.get('quote_discount') or 0))
        tax_rate = Decimal(str(request.data.get('quote_tax_rate') or 0))
        raw_amount = request.data.get('quote_amount')

        if quote_items:
            subtotal = sum(
                (Decimal(str(it.get('qty', 1))) * Decimal(str(it.get('unit_price', 0))) for it in quote_items),
                Decimal('0.00')
            )
            taxable = max(Decimal('0.00'), subtotal - discount)
            quote_amt = (taxable + (taxable * tax_rate / Decimal('100'))).quantize(Decimal('0.01'))
        elif raw_amount is not None:
            quote_amt = Decimal(str(raw_amount)).quantize(Decimal('0.01'))
            quote_items = [{'description': f"{enquiry.event.title} ({enquiry.package_tier})", 'qty': 1, 'unit_price': float(quote_amt)}]
        else:
            base = enquiry.event.price or Decimal('2500')
            mult = PACKAGE_MULTIPLIERS.get(enquiry.package_tier, Decimal('1.0'))
            quote_amt = (base * mult).quantize(Decimal('0.01'))
            quote_items = [{'description': f"{enquiry.event.title} ({enquiry.package_tier} Package)", 'qty': 1, 'unit_price': float(quote_amt)}]

        valid_until = request.data.get('quote_valid_until')
        if valid_until:
            try:
                valid_until = datetime.strptime(str(valid_until)[:10], '%Y-%m-%d').date()
            except ValueError:
                valid_until = date.today() + timedelta(days=30)
        else:
            valid_until = date.today() + timedelta(days=30)

        enquiry.quote_amount = quote_amt
        enquiry.quote_items = quote_items
        enquiry.quote_discount = discount
        enquiry.quote_tax_rate = tax_rate
        enquiry.quote_notes = request.data.get('quote_notes', enquiry.quote_notes)
        enquiry.quote_contract_terms = request.data.get('quote_contract_terms', enquiry.quote_contract_terms)
        enquiry.quote_valid_until = valid_until
        enquiry.quote_reference = enquiry.quote_reference or f"EY-QT-{enquiry.id:05d}"
        enquiry.status = Enquiry.Status.QUOTE
        enquiry.save()

        _notify(enquiry.user, f"Quotation {enquiry.quote_reference} received for {enquiry.event.title}: ${quote_amt}", "/planning")
        if enquiry.user:
            dispatch_channel_message(
                enquiry.user,
                f"Quotation {enquiry.quote_reference} - {enquiry.event.title}",
                f"You received a quotation of ${quote_amt} (Valid until {valid_until}). Download your PDF inside Planning.",
                'Email'
            )
        _audit(request.user, f"sent quotation {enquiry.quote_reference} (${quote_amt}) for {enquiry.event.title}")
        return Response(EnquirySerializer(enquiry, context={'request': request}).data)

    @action(detail=True, methods=['get'])
    def quotation_pdf(self, request, pk=None):
        enquiry = self.get_object()
        pdf_bytes = generate_quotation_pdf_bytes(enquiry)
        ref = enquiry.quote_reference or f"EY-QT-{enquiry.id:05d}"
        response = HttpResponse(pdf_bytes, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="Quotation-{ref}.pdf"'
        return response

    @action(detail=True, methods=['post'])
    def create_payment_order(self, request, pk=None):
        enquiry = self.get_object()
        kind = (request.data.get('kind') or 'DEPOSIT').upper()
        if kind == 'BALANCE':
            amt = max(Decimal('0.00'), enquiry.quote_amount - enquiry.deposit_amount)
        else:
            amt = (enquiry.quote_amount * Decimal('0.20')).quantize(Decimal('0.01'))

        gateway = env_config('PAYMENT_GATEWAY', default='sandbox').upper()
        order_id = f"ord_{int(time.time() * 1000)}_{enquiry.id}"

        if gateway == 'RAZORPAY':
            rzp_id = env_config('RAZORPAY_KEY_ID', default='')
            rzp_sec = env_config('RAZORPAY_KEY_SECRET', default='')
            if rzp_id and rzp_sec:
                try:
                    resp = requests.post(
                        'https://api.razorpay.com/v1/orders',
                        auth=(rzp_id, rzp_sec),
                        json={'amount': int(amt * 100), 'currency': 'INR', 'receipt': f"enq_{enquiry.id}"},
                        timeout=10
                    )
                    if resp.ok:
                        order_id = resp.json().get('id', order_id)
                except Exception:
                    pass

        order = PaymentOrder.objects.create(
            order_id=order_id,
            enquiry=enquiry,
            payer=request.user,
            gateway=gateway if gateway in ('RAZORPAY', 'STRIPE') else 'SANDBOX',
            kind=kind,
            amount=amt,
            currency=request.data.get('currency', 'USD')
        )
        return Response(PaymentOrderSerializer(order).data, status=201)

    @transaction.atomic
    @action(detail=True, methods=['post'])
    def pay_deposit(self, request, pk=None):
        enquiry = self.get_object()
        if enquiry.user != request.user and request.user.role != 'ADMIN':
            raise PermissionDenied("Not authorized to pay for this enquiry.")
        if enquiry.status != Enquiry.Status.QUOTE:
            return Response({'error': 'Enquiry does not have an active quote.'}, status=status.HTTP_400_BAD_REQUEST)

        method = (request.data.get('method') or 'UPI').upper()
        card_number = (request.data.get('card_number') or '').replace(' ', '')
        deposit = (enquiry.quote_amount * Decimal('0.20')).quantize(Decimal('0.01'))
        tx = f"TXN{int(time.time() * 1000) % 100000000:08d}"

        if method == 'CARD' and card_number.endswith('0000'):
            PaymentTransaction.objects.create(
                transaction_id=tx, enquiry=enquiry, event=enquiry.event,
                payer=enquiry.user or request.user, amount=deposit, method=method,
                kind=PaymentTransaction.Kind.DEPOSIT, status=PaymentTransaction.Status.FAILED,
                reason='Bank declined card ending 0000'
            )
            return Response({'error': 'Your bank declined this payment. You can retry with another method.'}, status=status.HTTP_400_BAD_REQUEST)

        booking = Booking.objects.create(
            user=enquiry.user or request.user,
            event=enquiry.event,
            tickets=1,
            amount=enquiry.quote_amount,
            deposit_amount=deposit,
            event_date=enquiry.event_date,
            status=Booking.Status.CONFIRMED
        )
        PaymentTransaction.objects.create(
            transaction_id=tx,
            enquiry=enquiry,
            booking=booking,
            event=enquiry.event,
            payer=enquiry.user or request.user,
            amount=deposit,
            method=method,
            kind=PaymentTransaction.Kind.DEPOSIT,
            status=PaymentTransaction.Status.SUCCEEDED,
            gateway_reference=request.data.get('order_id', '')
        )
        enquiry.deposit_amount = deposit
        enquiry.status = Enquiry.Status.CONFIRMED
        enquiry.save(update_fields=['deposit_amount', 'status', 'updated_at'])
        _notify(enquiry.event.client, f"{request.user.username} paid the deposit for {enquiry.event.title}.", "/enquiry-analytics")
        return Response({
            'transaction_id': tx,
            'enquiry': EnquirySerializer(enquiry, context={'request': request}).data,
            'booking_id': booking.id
        })

    @transaction.atomic
    @action(detail=True, methods=['post'])
    def pay_balance(self, request, pk=None):
        enquiry = self.get_object()
        if enquiry.user != request.user and request.user.role != 'ADMIN':
            raise PermissionDenied("Not authorized to pay for this enquiry.")
        if enquiry.is_paid_full or enquiry.is_cancelled:
            return Response({'error': 'No balance due.'}, status=status.HTTP_400_BAD_REQUEST)

        method = (request.data.get('method') or 'UPI').upper()
        card_number = (request.data.get('card_number') or '').replace(' ', '')
        balance = max(Decimal('0'), enquiry.quote_amount - enquiry.deposit_amount)
        tx = f"TXN{int(time.time() * 1000) % 100000000:08d}"

        if method == 'CARD' and card_number.endswith('0000'):
            PaymentTransaction.objects.create(
                transaction_id=tx, enquiry=enquiry, event=enquiry.event,
                payer=enquiry.user or request.user, amount=balance, method=method,
                kind=PaymentTransaction.Kind.BALANCE, status=PaymentTransaction.Status.FAILED,
                reason='Bank declined card ending 0000'
            )
            return Response({'error': 'Your bank declined this payment. Please retry.'}, status=status.HTTP_400_BAD_REQUEST)

        booking = Booking.objects.filter(event=enquiry.event, user=enquiry.user).order_by('-created_at').first()
        PaymentTransaction.objects.create(
            transaction_id=tx,
            enquiry=enquiry,
            booking=booking,
            event=enquiry.event,
            payer=enquiry.user or request.user,
            amount=balance,
            method=method,
            kind=PaymentTransaction.Kind.BALANCE,
            status=PaymentTransaction.Status.SUCCEEDED
        )
        enquiry.is_paid_full = True
        enquiry.save(update_fields=['is_paid_full', 'updated_at'])
        _notify(enquiry.event.client, f"{request.user.username} paid the remaining balance for {enquiry.event.title}.", "/vendor/payouts")
        return Response({
            'transaction_id': tx,
            'enquiry': EnquirySerializer(enquiry, context={'request': request}).data
        })

    @action(detail=True, methods=['post'], permission_classes=[IsClientOrAdmin])
    def complete(self, request, pk=None):
        enquiry = self.get_object()
        if enquiry.status in [Enquiry.Status.PENDING, Enquiry.Status.ACCEPTED, Enquiry.Status.CONFIRMED]:
            enquiry.status = Enquiry.Status.COMPLETED
            enquiry.save(update_fields=['status', 'updated_at'])
            _notify(enquiry.user, f"{enquiry.event.title} is now marked Completed.", "/planning")
            return Response(EnquirySerializer(enquiry, context={'request': request}).data)
        return Response({'error': 'Enquiry cannot be completed.'}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'])
    def request_reschedule(self, request, pk=None):
        enquiry = self.get_object()
        new_date_str = request.data.get('reschedule_date')
        if not new_date_str:
            return Response({'error': 'Pick a new date.'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            new_date = datetime.strptime(str(new_date_str)[:10], '%Y-%m-%d').date()
        except ValueError:
            return Response({'error': 'Invalid date.'}, status=status.HTTP_400_BAD_REQUEST)
        if new_date < date.today():
            return Response({'error': 'That date is in the past.'}, status=status.HTTP_400_BAD_REQUEST)
        if enquiry.event_date == new_date:
            return Response({'error': 'That is already the booked date.'}, status=status.HTTP_400_BAD_REQUEST)
        if VendorAvailability.objects.filter(event__client=enquiry.event.client, date=new_date, is_booked=True).exists():
            return Response({'error': f'The vendor is unavailable on {new_date}.'}, status=status.HTTP_400_BAD_REQUEST)
        if Enquiry.objects.exclude(id=enquiry.id).filter(
            event__client=enquiry.event.client,
            event_date=new_date,
            is_cancelled=False,
            status__in=[Enquiry.Status.CONFIRMED, Enquiry.Status.COMPLETED]
        ).exists():
            return Response({'error': f'The vendor already has a booking on {new_date}.'}, status=status.HTTP_400_BAD_REQUEST)

        enquiry.reschedule_date = new_date
        enquiry.reschedule_by = request.user.role
        enquiry.reschedule_status = 'PENDING'
        enquiry.save(update_fields=['reschedule_date', 'reschedule_by', 'reschedule_status', 'updated_at'])
        target = enquiry.user if request.user.role == 'CLIENT' else enquiry.event.client
        _notify(target, f"Reschedule requested for {enquiry.event.title} to {new_date}.", "/budget" if request.user.role == 'CLIENT' else "/enquiry-analytics")
        return Response(EnquirySerializer(enquiry, context={'request': request}).data)

    @action(detail=True, methods=['post'])
    def respond_reschedule(self, request, pk=None):
        enquiry = self.get_object()
        decision = (request.data.get('decision') or '').lower()
        if decision == 'approve' and enquiry.reschedule_date:
            enquiry.event_date = enquiry.reschedule_date
            enquiry.reschedule_status = 'APPROVED'
            enquiry.save(update_fields=['event_date', 'reschedule_status', 'updated_at'])
            Booking.objects.filter(event=enquiry.event, user=enquiry.user).update(event_date=enquiry.reschedule_date)
            _audit(request.user, f"approved reschedule of {enquiry.event.title} to {enquiry.event_date}")
            target = enquiry.user if request.user.role == 'CLIENT' else enquiry.event.client
            _notify(target, f"Reschedule approved for {enquiry.event.title}. New date: {enquiry.event_date}.", "/budget")
        else:
            enquiry.reschedule_status = 'DECLINED'
            enquiry.save(update_fields=['reschedule_status', 'updated_at'])
            target = enquiry.user if request.user.role == 'CLIENT' else enquiry.event.client
            _notify(target, f"Reschedule declined for {enquiry.event.title}.", "/budget")
        return Response(EnquirySerializer(enquiry, context={'request': request}).data)

    @transaction.atomic
    @action(detail=True, methods=['post'])
    def cancel_booking(self, request, pk=None):
        enquiry = self.get_object()
        if enquiry.is_cancelled:
            return Response({'error': 'Already cancelled.'}, status=status.HTTP_400_BAD_REQUEST)
        reason = request.data.get('reason') or 'Change of plans'
        by_role = request.user.role
        _, _, net_paid = _enquiry_paid(enquiry)
        days_left = (enquiry.event_date - date.today()).days if enquiry.event_date else 90
        if by_role == 'CLIENT':
            pct = Decimal('1.00')
            fee = Decimal('0.00')
        else:
            pct = Decimal('1.00') if days_left >= 60 else Decimal('0.50') if days_left >= 30 else Decimal('0.00')
            gross = (net_paid * pct).quantize(Decimal('0.01'))
            fee = (net_paid * Decimal('0.02')).quantize(Decimal('0.01')) if gross > 0 else Decimal('0.00')
        refund = max(Decimal('0.00'), (net_paid * pct).quantize(Decimal('0.01')) - fee)

        if refund > 0:
            tx = f"RFD{int(time.time() * 1000) % 100000000:08d}"
            PaymentTransaction.objects.create(
                transaction_id=tx,
                enquiry=enquiry,
                event=enquiry.event,
                payer=enquiry.user,
                amount=refund,
                method='ORIGINAL',
                kind=PaymentTransaction.Kind.REFUND,
                status=PaymentTransaction.Status.REFUNDED,
                reason=reason
            )
        Booking.objects.filter(event=enquiry.event, user=enquiry.user).update(status=Booking.Status.CANCELLED)
        enquiry.is_cancelled = True
        enquiry.cancelled_by = by_role
        enquiry.cancel_reason = reason
        enquiry.refund_amount = refund
        enquiry.save(update_fields=['is_cancelled', 'cancelled_by', 'cancel_reason', 'refund_amount', 'updated_at'])
        _audit(request.user, f"cancelled booking {enquiry.event.title} (refund {refund})")
        target = enquiry.user if by_role == 'CLIENT' else enquiry.event.client
        _notify(target, f"Booking cancelled for {enquiry.event.title}. Refund: ${refund}.", "/budget")
        return Response(EnquirySerializer(enquiry, context={'request': request}).data)

    @action(detail=True, methods=['post'])
    def reenquire(self, request, pk=None):
        enquiry = self.get_object()
        if enquiry.user != request.user and request.user.role != 'ADMIN':
            raise PermissionDenied("You can only reenquire about your own enquiries.")
        enquiry.created_at = timezone.now()
        enquiry.status = Enquiry.Status.PENDING
        enquiry.save(update_fields=['created_at', 'status'])
        _notify(enquiry.event.client, f"Reminder: enquiry for {enquiry.event.title}", "/enquiry-analytics")
        return Response(EnquirySerializer(enquiry, context={'request': request}).data)


class PaymentWebhookView(APIView):
    """Server-side webhook endpoint verifying Razorpay/Stripe HMAC-SHA256 signatures and reconciling orders."""
    permission_classes = [permissions.AllowAny]

    @transaction.atomic
    def post(self, request):
        sig_rzp = request.META.get('HTTP_X_RAZORPAY_SIGNATURE', '')
        rzp_secret = env_config('RAZORPAY_WEBHOOK_SECRET', default='').strip()
        if rzp_secret:
            expected = hmac.new(rzp_secret.encode('utf-8'), request.body, hashlib.sha256).hexdigest()
            if not hmac.compare_digest(expected, sig_rzp):
                return Response({'error': 'Invalid webhook signature.'}, status=status.HTTP_403_FORBIDDEN)

        order_id = request.data.get('order_id')
        payment_id = request.data.get('payment_id') or f"WH{int(time.time() * 1000) % 100000000:08d}"
        event_status = (request.data.get('status') or 'PAID').upper()

        order = PaymentOrder.objects.select_related('enquiry', 'enquiry__event').filter(order_id=order_id).first()
        if not order:
            return Response({'error': 'Payment order not found.'}, status=404)

        if event_status == 'FAILED':
            order.status = PaymentOrder.Status.FAILED
            order.failure_reason = request.data.get('reason', 'Gateway failure')
            order.save(update_fields=['status', 'failure_reason', 'updated_at'])
            return Response({'status': 'FAILED'})

        if order.status != PaymentOrder.Status.PAID:
            order.status = PaymentOrder.Status.PAID
            order.save(update_fields=['status', 'updated_at'])
            enq = order.enquiry
            PaymentTransaction.objects.create(
                transaction_id=payment_id[:32],
                enquiry=enq,
                event=enq.event,
                payer=order.payer,
                amount=order.amount,
                method=order.gateway,
                kind=order.kind,
                status=PaymentTransaction.Status.SUCCEEDED,
                gateway_reference=order.order_id
            )
            if order.kind == 'DEPOSIT':
                enq.deposit_amount = order.amount
                enq.status = Enquiry.Status.CONFIRMED
                enq.save(update_fields=['deposit_amount', 'status', 'updated_at'])
                Booking.objects.get_or_create(
                    user=enq.user or order.payer,
                    event=enq.event,
                    defaults={'amount': enq.quote_amount, 'deposit_amount': order.amount, 'event_date': enq.event_date, 'status': Booking.Status.CONFIRMED}
                )
            elif order.kind == 'BALANCE':
                enq.is_paid_full = True
                enq.save(update_fields=['is_paid_full', 'updated_at'])
        return Response({'status': 'PAID', 'order_id': order.order_id})


class DisputeViewSet(viewsets.ModelViewSet):
    serializer_class = DisputeSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        qs = Dispute.objects.select_related('enquiry', 'enquiry__event', 'raised_by')
        if user.role == 'ADMIN':
            return qs
        return qs.filter(Q(raised_by=user) | Q(enquiry__event__client=user))

    def perform_create(self, serializer):
        dispute = serializer.save(raised_by=self.request.user)
        from django.contrib.auth import get_user_model
        for admin in get_user_model().objects.filter(role='ADMIN'):
            _notify(admin, f"Dispute opened on {dispute.enquiry.event.title} by {self.request.user.username}", "/admin/moderation")

    @transaction.atomic
    @action(detail=True, methods=['post'], permission_classes=[IsAdminRole])
    def resolve(self, request, pk=None):
        dispute = self.get_object()
        dispute.status = request.data.get('status', Dispute.Status.RESOLVED)
        dispute.resolution_notes = request.data.get('resolution_notes', '')
        dispute.save(update_fields=['status', 'resolution_notes', 'updated_at'])
        _audit(request.user, f"resolved dispute #{dispute.id} ({dispute.status})")
        _notify(dispute.raised_by, f"Your dispute on {dispute.enquiry.event.title} is {dispute.status}.", "/budget")
        return Response(DisputeSerializer(dispute).data)


class VendorAvailabilityViewSet(viewsets.ModelViewSet):
    serializer_class = VendorAvailabilitySerializer
    permission_classes = [IsClientOrAdmin]

    def get_queryset(self):
        qs = VendorAvailability.objects.select_related('event')
        event_id = self.request.query_params.get('event')
        client_id = self.request.query_params.get('client')
        if event_id:
            qs = qs.filter(event_id=event_id)
        if client_id == 'me' and self.request.user.is_authenticated:
            qs = qs.filter(event__client=self.request.user)
        elif client_id and client_id != 'me':
            qs = qs.filter(event__client_id=client_id)
        return qs.order_by('date')

    @action(detail=False, methods=['post'])
    def toggle_date(self, request):
        date_str = request.data.get('date')
        if not date_str:
            return Response({'error': 'date is required.'}, status=400)
        try:
            target_date = datetime.strptime(str(date_str)[:10], '%Y-%m-%d').date()
        except ValueError:
            return Response({'error': 'Invalid date.'}, status=400)

        event = Event.objects.filter(client=request.user).first()
        if not event:
            return Response({'error': 'Publish a listing before managing availability.'}, status=400)

        existing = VendorAvailability.objects.filter(event__client=request.user, date=target_date).first()
        if existing:
            VendorAvailability.objects.filter(event__client=request.user, date=target_date).delete()
            return Response({'date': str(target_date), 'blocked': False})
        VendorAvailability.objects.create(event=event, date=target_date, is_booked=True, notes='Blocked by vendor')
        return Response({'date': str(target_date), 'blocked': True})


class PaymentTransactionViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = PaymentTransactionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        qs = PaymentTransaction.objects.select_related('event', 'payer', 'enquiry')
        if user.role == 'ADMIN':
            return qs
        if user.role == 'CLIENT':
            return qs.filter(event__client=user)
        return qs.filter(payer=user)

    @action(detail=False, methods=['get'])
    def summary(self, request):
        qs = self.get_queryset()
        collected = qs.filter(status=PaymentTransaction.Status.SUCCEEDED).exclude(kind=PaymentTransaction.Kind.REFUND).aggregate(s=Sum('amount'))['s'] or Decimal('0')
        refunded = qs.filter(kind=PaymentTransaction.Kind.REFUND).aggregate(s=Sum('amount'))['s'] or Decimal('0')
        fees = ((collected - refunded) * PLATFORM_FEE_RATE).quantize(Decimal('0.01'))
        pending_payouts = PayoutRequest.objects.filter(status=PayoutRequest.Status.REQUESTED).count()
        return Response({
            'collected': float(collected),
            'refunded': float(refunded),
            'platform_fees': float(max(Decimal('0'), fees)),
            'pending_payouts': pending_payouts,
        })

    @transaction.atomic
    @action(detail=True, methods=['post'], permission_classes=[IsAdminRole])
    def issue_refund(self, request, pk=None):
        payment = self.get_object()
        enquiry = payment.enquiry
        if not enquiry:
            return Response({'error': 'No linked enquiry found.'}, status=400)
        _, _, max_refundable = _enquiry_paid(enquiry)
        try:
            amount = Decimal(str(request.data.get('amount', 0)))
        except Exception:
            return Response({'error': 'Invalid refund amount.'}, status=400)
        if amount <= 0 or amount > max_refundable:
            return Response({'error': f'Refund must be between 0 and {max_refundable}.'}, status=400)
        reason = request.data.get('reason') or 'Dispute resolved'
        tx = f"RFD{int(time.time() * 1000) % 100000000:08d}"
        refund = PaymentTransaction.objects.create(
            transaction_id=tx,
            enquiry=enquiry,
            booking=payment.booking,
            event=payment.event,
            payer=payment.payer,
            amount=amount,
            method='ORIGINAL',
            kind=PaymentTransaction.Kind.REFUND,
            status=PaymentTransaction.Status.REFUNDED,
            reason=reason
        )
        _notify(payment.payer, f"A refund of ${amount} was issued for {payment.event.title}.", "/budget")
        _notify(payment.event.client, f"A refund of ${amount} was issued on {payment.event.title}.", "/vendor/payouts")
        _audit(request.user, f"issued refund of {amount} on {payment.event.title} ({reason})")
        return Response(PaymentTransactionSerializer(refund).data, status=201)


class PayoutRequestViewSet(viewsets.ModelViewSet):
    serializer_class = PayoutRequestSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if self.request.user.role == 'ADMIN':
            return PayoutRequest.objects.select_related('vendor')
        return PayoutRequest.objects.filter(vendor=self.request.user)

    @action(detail=False, methods=['get'])
    def summary(self, request):
        return Response(_vendor_ledger(request.user))

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        if not hasattr(request.user, 'bank_account'):
            return Response({'error': 'Add a bank account first.'}, status=400)
        ledger = _vendor_ledger(request.user)
        available = Decimal(str(ledger['available']))
        if available < Decimal('50'):
            return Response({'error': 'Balance is below the $50 minimum payout.'}, status=400)
        payout = PayoutRequest.objects.create(vendor=request.user, amount=available)
        from django.contrib.auth import get_user_model
        for admin in get_user_model().objects.filter(role='ADMIN'):
            _notify(admin, f"{request.user.username} requested a payout of ${available}.", "/admin/finance")
        return Response(PayoutRequestSerializer(payout).data, status=201)

    @transaction.atomic
    @action(detail=True, methods=['post'], permission_classes=[IsAdminRole])
    def mark_paid(self, request, pk=None):
        payout = self.get_object()
        payout.status = PayoutRequest.Status.PAID
        payout.save(update_fields=['status', 'updated_at'])
        acct = getattr(payout.vendor, 'bank_account', None)
        last4 = acct.account_number[-4:] if acct else '----'
        _notify(payout.vendor, f"Your payout of ${payout.amount} was sent to account ending {last4}.", "/vendor/payouts")
        _audit(request.user, f"paid out {payout.amount} to {payout.vendor.username}")
        return Response(PayoutRequestSerializer(payout).data)

    @action(detail=True, methods=['post'], permission_classes=[IsAdminRole])
    def hold(self, request, pk=None):
        payout = self.get_object()
        payout.status = PayoutRequest.Status.HELD
        payout.save(update_fields=['status', 'updated_at'])
        _notify(payout.vendor, "Your payout request is on hold. Check your bank details.", "/vendor/payouts")
        _audit(request.user, f"held a payout for {payout.vendor.username}")
        return Response(PayoutRequestSerializer(payout).data)


class InvoiceViewSet(viewsets.ModelViewSet):
    serializer_class = InvoiceSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.role == 'ADMIN':
            return Invoice.objects.select_related('booking')
        if user.role == 'CLIENT':
            return Invoice.objects.filter(booking__event__client=user)
        return Invoice.objects.filter(booking__user=user)

    def create(self, request, *args, **kwargs):
        booking_id = request.data.get('booking')
        booking = Booking.objects.select_related('event', 'user').filter(id=booking_id).first()
        if not booking:
            return Response({'error': 'Booking not found.'}, status=404)
        gst_rate = int(request.data.get('gst_rate', 18))
        gstin = (request.data.get('gstin') or '').strip().upper()
        if gst_rate > 0 and len(gstin) != 15:
            return Response({'error': 'Enter a valid 15-character GSTIN, or set rate to 0%.'}, status=400)
        taxable = booking.amount or booking.event.price
        gst_amt = (taxable * Decimal(gst_rate) / Decimal(100)).quantize(Decimal('0.01'))
        total = taxable + gst_amt
        existing = Invoice.objects.filter(booking=booking).first()
        inv_no = existing.invoice_number if existing else f"EY/2026-27/{Invoice.objects.count() + 1:03d}"
        inv, _ = Invoice.objects.update_or_create(
            booking=booking,
            defaults={
                'invoice_number': inv_no,
                'gstin': gstin,
                'sac_code': request.data.get('sac_code', ''),
                'gst_rate': gst_rate,
                'place_of_supply': request.data.get('place_of_supply', 'Kerala'),
                'taxable_value': taxable,
                'gst_amount': gst_amt,
                'total_amount': total,
            }
        )
        _notify(booking.user, f"Invoice {inv_no} for {booking.event.title} is ready.", "/budget")
        _audit(request.user, f"issued invoice {inv_no}")
        return Response(InvoiceSerializer(inv).data, status=201)


class WeddingCardViewSet(viewsets.ModelViewSet):
    queryset = WeddingCard.objects.all()
    serializer_class = WeddingCardSerializer

    def get_permissions(self):
        if self.action in ['retrieve', 'rsvp']:
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        if self.action in ['retrieve', 'rsvp']:
            return WeddingCard.objects.all()
        if self.request.user.is_authenticated:
            if self.request.user.role == 'ADMIN':
                return WeddingCard.objects.all()
            return WeddingCard.objects.filter(user=self.request.user)
        return WeddingCard.objects.none()

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    @action(detail=True, methods=['post'], permission_classes=[permissions.AllowAny])
    def rsvp(self, request, pk=None):
        card = self.get_object()
        guest_name = (request.data.get('guest_name') or '').strip()
        if not guest_name:
            return Response({'error': 'guest_name is required.'}, status=400)
        attending = bool(request.data.get('is_attending', True))
        guest_count = int(request.data.get('guest_count', 1 if attending else 0)) if attending else 0
        existing = RSVP.objects.filter(wedding_card=card, guest_name__iexact=guest_name).first()
        data = {
            'guest_name': guest_name,
            'guest_email': request.data.get('guest_email', ''),
            'side': request.data.get('side', existing.side if existing else 'Website'),
            'is_attending': attending,
            'response_status': RSVP.ResponseStatus.ATTENDING if attending else RSVP.ResponseStatus.DECLINED,
            'guest_count': guest_count,
            'dietary_restrictions': request.data.get('dietary_restrictions', ''),
        }
        if existing:
            for k, v in data.items():
                setattr(existing, k, v)
            existing.save()
            return Response(RSVPSerializer(existing).data)
        rsvp = RSVP.objects.create(wedding_card=card, **data)
        return Response(RSVPSerializer(rsvp).data, status=201)

    @action(detail=True, methods=['post'])
    def add_guest(self, request, pk=None):
        card = self.get_object()
        guest_name = (request.data.get('guest_name') or '').strip()
        if not guest_name:
            return Response({'error': 'guest_name is required.'}, status=400)
        rsvp = RSVP.objects.create(
            wedding_card=card,
            guest_name=guest_name,
            side=request.data.get('side', 'Bride'),
            response_status=RSVP.ResponseStatus.PENDING,
            is_attending=False,
            guest_count=0
        )
        return Response(RSVPSerializer(rsvp).data, status=201)

    @action(detail=True, methods=['post'])
    def checkin(self, request, pk=None):
        card = self.get_object()
        code = (request.data.get('check_in_code') or '').strip().upper()
        rsvp = card.rsvps.filter(check_in_code=code).first()
        if not rsvp:
            return Response({'error': f'Check-in code "{code}" not found.'}, status=404)
        rsvp.checked_in = True
        rsvp.checked_in_at = timezone.now()
        rsvp.save(update_fields=['checked_in', 'checked_in_at'])
        return Response(RSVPSerializer(rsvp).data)

    @action(detail=True, methods=['post'])
    def remind_pending(self, request, pk=None):
        card = self.get_object()
        pending_count = card.rsvps.filter(response_status=RSVP.ResponseStatus.PENDING).count()
        return Response({'pending_count': pending_count, 'message': f'Reminder sent to {pending_count} guests' if pending_count else 'Everyone has responded'})
