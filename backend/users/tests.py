import hashlib
import hmac
import json
import time
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from events.models import Venue, Event, Enquiry, WeddingCard, PaymentOrder, Dispute
from interactions.models import ChatMessage
from users.models import Subscription
from users.security import _totp_at

User = get_user_model()


class ProductionReadinessTests(TestCase):
    def setUp(self):
        self.api = APIClient()
        self.admin = User.objects.create_user(username='sec_adm', email='sa@e.com', password='Password123!', role='ADMIN')
        self.vendor = User.objects.create_user(username='sec_vend', email='sv@e.com', password='Password123!', role='CLIENT')
        self.couple = User.objects.create_user(username='sec_cpl', email='sc@e.com', password='Password123!', role='USER')
        Subscription.objects.create(client=self.vendor, period='6 months', status='APPROVED')
        self.venue = Venue.objects.create(name='Seafront', address='Kochi', capacity=200)
        self.event = Event.objects.create(
            title='Kochi Coastal Venue',
            description='Beachside celebration',
            category='RECEPTION',
            venue=self.venue,
            client=self.vendor,
            date=timezone.now() + timedelta(days=60),
            price=Decimal('3000.00'),
            latitude=9.9312,
            longitude=76.2673
        )

    def test_login_password_verification_and_brute_force_lockout(self):
        # Wrong password rejected (400), then locked on 5th attempt (429 on 6th)
        for _ in range(5):
            r = self.api.post('/api/auth/login/', {'username': 'sec_cpl', 'password': 'wrongpassword'}, format='json')
            self.assertEqual(r.status_code, 400)
        locked = self.api.post('/api/auth/login/', {'username': 'sec_cpl', 'password': 'Password123!'}, format='json')
        self.assertEqual(locked.status_code, 429)

    def test_admin_totp_mfa_and_privacy_export(self):
        self.api.force_authenticate(user=self.admin)
        setup = self.api.post('/api/users/mfa/', {'action': 'setup'}, format='json')
        self.assertEqual(setup.status_code, 200)
        secret = setup.data['secret']
        code = _totp_at(secret, int(time.time() // 30))
        enable = self.api.post('/api/users/mfa/', {'action': 'enable', 'code': code}, format='json')
        self.assertTrue(enable.data['mfa_enabled'])

        # Logging in as admin without MFA prompts for mfa_required
        anon = APIClient()
        step1 = anon.post('/api/auth/login/', {'username': 'sec_adm', 'password': 'Password123!'}, format='json')
        self.assertTrue(step1.data.get('mfa_required'))
        step2 = anon.post('/api/auth/login/', {'username': 'sec_adm', 'password': 'Password123!', 'mfa_code': code}, format='json')
        self.assertEqual(step2.status_code, 200)

        # Privacy data export
        export = self.api.get('/api/users/privacy/')
        self.assertEqual(export.status_code, 200)
        self.assertEqual(export.data['profile']['username'], 'sec_adm')

    def test_otp_contact_verification(self):
        self.api.force_authenticate(user=self.couple)
        with patch('users.views.generate_otp_code', return_value='654321'):
            s_res = self.api.post('/api/users/verify-contact/', {'action': 'send_otp', 'channel': 'email'}, format='json')
            self.assertEqual(s_res.status_code, 200)
        c_res = self.api.post('/api/users/verify-contact/', {'action': 'confirm_otp', 'channel': 'email', 'code': '654321'}, format='json')
        self.assertEqual(c_res.status_code, 200)
        self.assertTrue(c_res.data['is_email_verified'])

    def test_quotation_pdf_and_hmac_webhook_and_disputes(self):
        enq = Enquiry.objects.create(event=self.event, user=self.couple, name='Priya', mobile_number='9999999999')
        self.api.force_authenticate(user=self.vendor)
        q_res = self.api.post(f'/api/events/enquiries/{enq.id}/send_quote/', {
            'quote_items': [{'description': 'Main Hall', 'qty': 1, 'unit_price': 3000}],
            'quote_tax_rate': 10,
            'quote_discount': 200
        }, format='json')
        self.assertEqual(q_res.status_code, 200)
        self.assertEqual(Decimal(str(q_res.data['quote_amount'])), Decimal('3080.00'))

        # PDF export check
        self.api.force_authenticate(user=self.couple)
        pdf_res = self.api.get(f'/api/events/enquiries/{enq.id}/quotation_pdf/')
        self.assertEqual(pdf_res.status_code, 200)
        self.assertEqual(pdf_res['Content-Type'], 'application/pdf')
        self.assertTrue(pdf_res.content.startswith(b'%PDF-1.4'))

        # Payment order + HMAC-SHA256 verified webhook
        ord_res = self.api.post(f'/api/events/enquiries/{enq.id}/create_payment_order/', {'kind': 'DEPOSIT'}, format='json')
        self.assertEqual(ord_res.status_code, 201)
        order_id = ord_res.data['order_id']

        body = json.dumps({'order_id': order_id, 'payment_id': 'PAY_WH_123', 'status': 'PAID'}).encode('utf-8')
        secret = 'test_webhook_secret'
        sig = hmac.new(secret.encode('utf-8'), body, hashlib.sha256).hexdigest()
        with patch('events.views.env_config', return_value=secret):
            bad_wh = APIClient().post('/api/events/payments/webhook/', data=body, content_type='application/json', HTTP_X_RAZORPAY_SIGNATURE='invalid')
            self.assertEqual(bad_wh.status_code, 403)
            ok_wh = APIClient().post('/api/events/payments/webhook/', data=body, content_type='application/json', HTTP_X_RAZORPAY_SIGNATURE=sig)
            self.assertEqual(ok_wh.status_code, 200)

        enq.refresh_from_db()
        self.assertEqual(enq.status, 'CONFIRMED')

        # Dispute open & admin resolve
        d_res = self.api.post('/api/events/disputes/', {'enquiry': enq.id, 'reason': 'Lighting mismatch'}, format='json')
        self.assertEqual(d_res.status_code, 201)
        self.api.force_authenticate(user=self.admin)
        r_res = self.api.post(f"/api/events/disputes/{d_res.data['id']}/resolve/", {'status': 'RESOLVED', 'resolution_notes': 'Credited'}, format='json')
        self.assertEqual(r_res.status_code, 200)
        self.assertEqual(Dispute.objects.get(id=d_res.data['id']).status, 'RESOLVED')

    def test_distance_filtering_qr_checkin_and_read_receipts(self):
        # Near Kochi (within 25km)
        near = self.api.get('/api/events/events/?lat=9.95&lng=76.27&radius_km=25')
        self.assertEqual(near.data['count'], 1)
        # Far away (should exclude)
        far = self.api.get('/api/events/events/?lat=28.61&lng=77.20&radius_km=25')
        self.assertEqual(far.data['count'], 0)

        # Guest QR check-in
        self.api.force_authenticate(user=self.couple)
        card = WeddingCard.objects.create(user=self.couple, bride_name='A', groom_name='B', date=timezone.now() + timedelta(days=30), venue=self.venue)
        rsvp = self.api.post(f'/api/events/wedding-cards/{card.id}/rsvp/', {'guest_name': 'Ravi', 'is_attending': True, 'guest_count': 2}, format='json')
        code = rsvp.data['check_in_code']
        chk = self.api.post(f'/api/events/wedding-cards/{card.id}/checkin/', {'check_in_code': code}, format='json')
        self.assertEqual(chk.status_code, 200)
        self.assertTrue(chk.data['checked_in'])

        # Chat read receipts
        ChatMessage.objects.create(sender=self.vendor, room_group_name='enq_1', message='Hello!')
        mr = self.api.post('/api/interactions/messages/mark_read/', {'room': 'enq_1'}, format='json')
        self.assertEqual(mr.data['marked_read'], 1)

    def test_pagination_and_sql_aggregated_admin_overview(self):
        # Verify pagination envelope and bounded query count on event list
        with self.assertNumQueries(3):
            res = self.api.get('/api/events/events/?page_size=20')
        self.assertEqual(res.status_code, 200)
        self.assertIn('results', res.data)
        self.assertIn('count', res.data)

        # Verify SQL-aggregated AdminOverviewView & Payment summary
        self.api.force_authenticate(user=self.admin)
        ov = self.api.get('/api/admin/overview/')
        self.assertEqual(ov.status_code, 200)
        self.assertEqual(ov.data['total_users'], 3)
        self.assertEqual(ov.data['total_listings'], 1)

        ps = self.api.get('/api/events/payments/summary/')
        self.assertEqual(ps.status_code, 200)
        self.assertIn('collected', ps.data)

        # Verify DB index usage in SQLite query plan for geo/category filters
        from django.db import connection
        with connection.cursor() as cursor:
            cursor.execute("EXPLAIN QUERY PLAN SELECT id FROM events_event WHERE category = 'RECEPTION' ORDER BY created_at DESC LIMIT 50")
            plan = ' '.join(str(r) for r in cursor.fetchall())
            self.assertIn('idx_event_cat_created', plan)

        # Verify universal keyword search (?q=...) across title/category/vendor/country
        q_title = self.api.get('/api/events/events/?q=Kochi')
        self.assertEqual(q_title.data['count'], 1)
        q_vendor = self.api.get('/api/events/events/?q=sec_vend')
        self.assertEqual(q_vendor.data['count'], 1)

    def test_planning_workspace_ceremonies_documents_and_permissions(self):
        self.api.force_authenticate(user=self.couple)
        # Seed default checklists, bulk action & reorder
        seed = self.api.post('/api/planning/checklists/seed_defaults/', {}, format='json')
        self.assertEqual(seed.status_code, 200)
        self.assertGreaterEqual(len(seed.data['checklists']), 6)
        first_item = seed.data['checklists'][0]['items'][0]
        second_item = seed.data['checklists'][0]['items'][1]
        bulk = self.api.post('/api/planning/checklist-items/bulk_action/', {'ids': [first_item['id']], 'action': 'complete'}, format='json')
        self.assertEqual(bulk.data['updated'], 1)
        reord = self.api.post('/api/planning/checklist-items/reorder/', {'ordered_ids': [second_item['id'], first_item['id']]}, format='json')
        self.assertEqual(reord.data['reordered'], 2)

        # Multi-event ceremony auto-syncs TimelineMilestone
        cer = self.api.post('/api/planning/ceremonies/', {
            'event_type': 'HALDI',
            'title': 'Morning Haldi Ceremony',
            'event_date': '2027-02-12',
            'venue_name': 'Courtyard Lawn',
            'guest_estimate': 80,
            'budget_allocation': '25000.00',
        }, format='json')
        self.assertEqual(cer.status_code, 201)
        ms = self.api.get('/api/planning/timeline-milestones/')
        self.assertTrue(any(m['ceremony'] == cer.data['id'] for m in ms.data['results']))

        # Document upload & workspace overview real aggregations
        doc = self.api.post('/api/planning/documents/', {
            'title': 'Venue Contract Draft',
            'doc_type': 'CONTRACT',
            'external_url': 'https://example.com/contract.pdf',
        }, format='json')
        self.assertEqual(doc.status_code, 201)

        ov = self.api.get('/api/planning/overview/')
        self.assertEqual(ov.status_code, 200)
        self.assertGreaterEqual(ov.data['tasks']['completed'], 1)
        self.assertEqual(ov.data['ceremonies_count'], 1)
        self.assertEqual(ov.data['documents_count'], 1)

        # Invite VIEWER collaborator & verify read-only enforcement vs unauthorized user isolation
        groups = self.api.get('/api/planning/groups/')
        gid = groups.data['results'][0]['id']
        viewer = User.objects.create_user(username='aunt_viewer', email='av@e.com', password='Password123!', role='USER')
        inv = self.api.post(f'/api/planning/groups/{gid}/invite/', {'identifier': 'aunt_viewer', 'role': 'VIEWER'}, format='json')
        self.assertEqual(inv.status_code, 201)

        self.api.force_authenticate(user=viewer)
        # Viewer can read shared workspace overview & documents
        self.assertEqual(self.api.get('/api/planning/overview/').data['ceremonies_count'], 1)
        # Viewer cannot modify workspace data
        deny = self.api.post('/api/planning/ceremonies/', {'title': 'Unauthorized Edit', 'event_type': 'CUSTOM'}, format='json')
        self.assertEqual(deny.status_code, 403)

        # Uninvited user is strictly isolated (cannot see couple's documents)
        outsider = User.objects.create_user(username='stranger_u', email='st@e.com', password='Password123!', role='USER')
        self.api.force_authenticate(user=outsider)
        self.assertEqual(self.api.get('/api/planning/documents/').data['count'], 0)
