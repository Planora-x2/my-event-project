from datetime import date, timedelta
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from events.models import Venue, Event, Enquiry, VendorAvailability, WeddingCard, RSVP, Booking
from users.models import Subscription, VendorVerification

User = get_user_model()


class RevampWorkflowTests(TestCase):
    def setUp(self):
        self.client_api = APIClient()
        self.admin = User.objects.create_user(username='adm', email='a@e.com', password='Password123!', role='ADMIN')
        self.vendor = User.objects.create_user(username='vend', email='v@e.com', password='Password123!', role='CLIENT')
        self.couple = User.objects.create_user(username='cpl', email='c@e.com', password='Password123!', role='USER')
        Subscription.objects.create(client=self.vendor, period='6 months', status='APPROVED')
        self.venue = Venue.objects.create(name='Grand Hall', address='Kochi', capacity=400)
        self.event = Event.objects.create(
            title='Luxury Photography',
            description='Editorial wedding shoot',
            category='PHOTOGRAPHY',
            venue=self.venue,
            client=self.vendor,
            date=timezone.now() + timedelta(days=90),
            price=Decimal('2000.00')
        )

    def test_full_enquiry_quote_deposit_invoice_payout_flow(self):
        # Couple sends enquiry on an available future date
        future_date = (date.today() + timedelta(days=75)).isoformat()
        self.client_api.force_authenticate(user=self.couple)
        res = self.client_api.post(f'/api/events/events/{self.event.id}/track_enquiry/', {
            'name': 'Priya',
            'mobile_number': '9999999999',
            'event_date': future_date,
            'package_tier': 'Gold'
        }, format='json')
        self.assertEqual(res.status_code, 200)
        enq_id = res.data['enquiry']['id']

        # Vendor accepts and sends quote (Gold = 1.6 * 2000 = 3200)
        self.client_api.force_authenticate(user=self.vendor)
        self.assertEqual(self.client_api.post(f'/api/events/enquiries/{enq_id}/accept/').status_code, 200)
        quote_res = self.client_api.post(f'/api/events/enquiries/{enq_id}/send_quote/')
        self.assertEqual(quote_res.status_code, 200)
        self.assertEqual(Decimal(str(quote_res.data['quote_amount'])), Decimal('3200.00'))

        # Couple pays 20% deposit ($640)
        self.client_api.force_authenticate(user=self.couple)
        dep_res = self.client_api.post(f'/api/events/enquiries/{enq_id}/pay_deposit/', {'method': 'UPI'}, format='json')
        self.assertEqual(dep_res.status_code, 200)
        booking_id = dep_res.data['booking_id']

        # Vendor marks enquiry completed & creates GST invoice
        self.client_api.force_authenticate(user=self.vendor)
        self.assertEqual(self.client_api.post(f'/api/events/enquiries/{enq_id}/complete/').status_code, 200)
        inv_res = self.client_api.post('/api/events/invoices/', {
            'booking': booking_id,
            'gstin': '32ABCDE1234F1Z5',
            'gst_rate': 18,
            'place_of_supply': 'Kerala'
        }, format='json')
        self.assertEqual(inv_res.status_code, 201)

        # Vendor adds bank account & requests payout (640 - 4% = 614.40)
        bank_res = self.client_api.post('/api/users/bank-accounts/', {
            'account_holder': 'Vendor Co',
            'account_number': '123456789012',
            'ifsc_code': 'SBIN0001234'
        }, format='json')
        self.assertEqual(bank_res.status_code, 201)
        payout_res = self.client_api.post('/api/events/payouts/')
        self.assertEqual(payout_res.status_code, 201)
        self.assertEqual(Decimal(str(payout_res.data['amount'])), Decimal('614.40'))

    def test_blocked_date_prevents_enquiry(self):
        blocked = (date.today() + timedelta(days=40)).isoformat()
        self.client_api.force_authenticate(user=self.vendor)
        t_res = self.client_api.post('/api/events/availability/toggle_date/', {'date': blocked}, format='json')
        self.assertEqual(t_res.status_code, 200)
        self.assertTrue(t_res.data['blocked'])

        self.client_api.force_authenticate(user=self.couple)
        res = self.client_api.post(f'/api/events/events/{self.event.id}/track_enquiry/', {
            'name': 'Test',
            'mobile_number': '123456',
            'event_date': blocked
        }, format='json')
        self.assertEqual(res.status_code, 400)

    def test_seating_and_wedding_card_rsvp(self):
        self.client_api.force_authenticate(user=self.couple)
        card = WeddingCard.objects.create(
            user=self.couple,
            bride_name='Priya',
            groom_name='Rahul',
            date=timezone.now() + timedelta(days=120),
            venue=self.venue
        )
        rsvp_res = self.client_api.post(f'/api/events/wedding-cards/{card.id}/rsvp/', {
            'guest_name': 'Anil & family',
            'is_attending': True,
            'guest_count': 4,
            'dietary_restrictions': 'Vegetarian'
        }, format='json')
        self.assertEqual(rsvp_res.status_code, 201)

        # Auto-assign seating tables
        tables_res = self.client_api.post('/api/planning/seating-tables/auto_assign/')
        self.assertEqual(tables_res.status_code, 200)
        self.assertEqual(tables_res.data[0]['assignments'][0]['guest_name'], 'Anil & family')

    def test_tour_booking_list_restricted_to_admin(self):
        self.client_api.force_authenticate(user=self.couple)
        res = self.client_api.get('/api/tours/bookings/')
        self.assertEqual(res.status_code, 403)
