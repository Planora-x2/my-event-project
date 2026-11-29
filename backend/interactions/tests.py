from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch, MagicMock
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from events.models import Venue, Event, Enquiry, WeddingCard, VendorAvailability
from interactions.models import AIConfig
from interactions.ai_agent import _execute_tool
from planning.models import PlanningChecklist, TimelineMilestone, BudgetCategory, Collection, SeatingAssignment
from users.models import Subscription

User = get_user_model()


class AIAgentEndToEndTests(TestCase):
    def setUp(self):
        self.api = APIClient()
        self.admin = User.objects.create_user(username='ai_adm', email='aa@e.com', password='Password123!', role='ADMIN')
        self.vendor = User.objects.create_user(username='ai_vend', email='av@e.com', password='Password123!', role='CLIENT')
        self.couple = User.objects.create_user(username='ai_cpl', email='ac@e.com', password='Password123!', role='USER')
        self.sub = Subscription.objects.create(client=self.vendor, period='6 months', status='PENDING')
        self.venue = Venue.objects.create(name='Garden Palace', address='Kochi', capacity=300)
        self.event = Event.objects.create(
            title='Kochi Candid Photography',
            description='Wedding photography',
            category='PHOTOGRAPHY',
            venue=self.venue,
            client=self.vendor,
            date=timezone.now() + timedelta(days=90),
            price=Decimal('2200.00')
        )

    def test_couple_end_to_end_ai_wedding_planning(self):
        self.api.force_authenticate(user=self.couple)
        res = self.api.post('/api/interactions/ai_chat/', {
            'message': 'Plan my entire wedding for 2027-02-14 with $12000 budget'
        }, format='json')
        self.assertEqual(res.status_code, 200)
        self.assertTrue(len(res.data['actions_taken']) >= 1)
        self.assertEqual(PlanningChecklist.objects.filter(user=self.couple).count(), 1)
        self.assertEqual(TimelineMilestone.objects.filter(user=self.couple).count(), 6)
        self.assertEqual(BudgetCategory.objects.filter(user=self.couple).count(), 4)
        self.assertEqual(Collection.objects.filter(user=self.couple).count(), 1)
        self.assertEqual(WeddingCard.objects.filter(user=self.couple).count(), 1)
        self.assertTrue(SeatingAssignment.objects.filter(user=self.couple).exists())

        # History persistence
        hist = self.api.get('/api/interactions/ai_chat/')
        self.assertEqual(hist.status_code, 200)
        self.assertEqual(len(hist.data['turns']), 2)

    def test_role_based_tool_security(self):
        # Couple cannot invoke admin tool
        ctx_couple = {'request': None, 'user': self.couple, 'role': 'USER', 'actions_taken': [], 'vendors': []}
        denied = _execute_tool('approve_or_cancel_subscription', {'username': 'ai_vend', 'status': 'APPROVED'}, ctx_couple)
        self.assertIn('Permission denied', denied['error'])

        # Admin can approve subscription via AI
        self.api.force_authenticate(user=self.admin)
        res = self.api.post('/api/interactions/ai_chat/', {'message': 'Approve pending subscription'}, format='json')
        self.assertEqual(res.status_code, 200)
        self.sub.refresh_from_db()
        self.assertEqual(self.sub.status, 'APPROVED')

    def test_vendor_ai_accept_and_block_date(self):
        enq = Enquiry.objects.create(event=self.event, user=self.couple, name='Priya', mobile_number='9999999999')
        self.api.force_authenticate(user=self.vendor)
        res1 = self.api.post('/api/interactions/ai_chat/', {'message': 'Accept pending enquiry'}, format='json')
        self.assertEqual(res1.status_code, 200)
        enq.refresh_from_db()
        self.assertEqual(enq.status, 'ACCEPTED')

        res2 = self.api.post('/api/interactions/ai_chat/', {'message': 'Block 2027-01-15'}, format='json')
        self.assertEqual(res2.status_code, 200)
        self.assertTrue(VendorAvailability.objects.filter(event=self.event, date='2027-01-15').exists())

    @patch('interactions.ai_agent.env_config')
    @patch('interactions.ai_agent.requests.post')
    def test_gemini_function_calling_loop(self, mock_post, mock_env):
        def env_side_effect(key, default=''):
            if key == 'GEMINI_API_KEY':
                return 'fake-gemini-key'
            if key == 'AI_PROVIDER':
                return 'gemini'
            return default
        mock_env.side_effect = env_side_effect

        first_resp = MagicMock()
        first_resp.json.return_value = {
            'candidates': [{'content': {'parts': [{'functionCall': {'name': 'create_checklist', 'args': {'title': 'Haldi Checklist', 'items': ['Turmeric', 'Marigolds']}}}]}}]
        }
        second_resp = MagicMock()
        second_resp.json.return_value = {
            'candidates': [{'content': {'parts': [{'text': 'Created your Haldi Checklist with Turmeric and Marigolds.'}]}}]
        }
        mock_post.side_effect = [first_resp, second_resp]

        self.api.force_authenticate(user=self.couple)
        res = self.api.post('/api/interactions/ai_chat/', {'message': 'Create a Haldi checklist'}, format='json')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['provider'], 'gemini')
        self.assertIn('Haldi Checklist', res.data['response'])
        self.assertTrue(PlanningChecklist.objects.filter(user=self.couple, title='Haldi Checklist').exists())

    def test_ai_config_permissions(self):
        self.api.force_authenticate(user=self.couple)
        self.assertEqual(self.api.patch('/api/interactions/ai_config/', {'provider': 'local'}, format='json').status_code, 403)

        self.api.force_authenticate(user=self.admin)
        res = self.api.patch('/api/interactions/ai_config/', {'gemini_model': 'gemini-2.5-pro'}, format='json')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['gemini_model'], 'gemini-2.5-pro')
        self.assertEqual(AIConfig.objects.get(id=1).gemini_model, 'gemini-2.5-pro')
