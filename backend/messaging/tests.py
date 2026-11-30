from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from drivers.models import DriverProfile, DriverBooking

from .models import Conversation, Message

User = get_user_model()


class MessagingFlowTests(TestCase):
    def setUp(self):
        self.consumer = User.objects.create_user('cust', password='secret123', user_type='consumer')
        self.provider = User.objects.create_user(
            'drv', password='secret123', user_type='provider', service_type='driver')
        DriverProfile.objects.create(user=self.provider, hourly_rate=200)
        self.consumer_client = APIClient()
        self.consumer_client.force_authenticate(self.consumer)
        self.provider_client = APIClient()
        self.provider_client.force_authenticate(self.provider)

    def test_start_conversation_and_send_message(self):
        r = self.consumer_client.post('/api/messaging/conversations/',
                                      {'recipient_id': self.provider.pk, 'message': 'Hi, are you free?'},
                                      format='json')
        self.assertEqual(r.status_code, 201)
        conv_id = r.data['id']
        self.assertEqual(r.data['other_party_id'], self.provider.pk)
        self.assertEqual(r.data['other_party'], 'drv')
        self.assertEqual(r.data['message_count'], 1)

        # Provider replies.
        r2 = self.provider_client.post(f'/api/messaging/conversations/{conv_id}/messages/',
                                       {'body': 'Yes, tomorrow?'}, format='json')
        self.assertEqual(r2.status_code, 201)
        self.assertFalse(r2.data['is_mine'] is None)
        self.assertTrue(r2.data['is_mine'])

    def test_restart_returns_same_conversation(self):
        r1 = self.consumer_client.post('/api/messaging/conversations/',
                                       {'recipient_id': self.provider.pk}, format='json')
        r2 = self.consumer_client.post('/api/messaging/conversations/',
                                       {'recipient_id': self.provider.pk}, format='json')
        self.assertEqual(r1.data['id'], r2.data['id'])
        self.assertEqual(Conversation.objects.count(), 1)

    def test_unread_count_and_read_on_list(self):
        conv = self.consumer_client.post('/api/messaging/conversations/',
                                         {'recipient_id': self.provider.pk, 'message': 'hello'},
                                         format='json').data
        # Provider has 1 unread.
        r = self.provider_client.get('/api/messaging/unread-count/')
        self.assertEqual(r.data['unread'], 1)
        # Listing messages marks them read.
        self.provider_client.get(f"/api/messaging/conversations/{conv['id']}/messages/")
        r2 = self.provider_client.get('/api/messaging/unread-count/')
        self.assertEqual(r2.data['unread'], 0)

    def test_non_participant_blocked(self):
        stranger = User.objects.create_user('stranger', password='secret123', user_type='consumer')
        sc = APIClient()
        sc.force_authenticate(stranger)
        conv = self.consumer_client.post('/api/messaging/conversations/',
                                         {'recipient_id': self.provider.pk}, format='json').data
        r = sc.get(f"/api/messaging/conversations/{conv['id']}/messages/")
        self.assertEqual(r.status_code, 404)

    def test_empty_message_rejected(self):
        conv = self.consumer_client.post('/api/messaging/conversations/',
                                         {'recipient_id': self.provider.pk}, format='json').data
        r = self.consumer_client.post(f"/api/messaging/conversations/{conv['id']}/messages/",
                                      {'body': '   '}, format='json')
        self.assertEqual(r.status_code, 400)
