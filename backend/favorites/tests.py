from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from drivers.models import DriverProfile

from .models import Favorite

User = get_user_model()


class FavoriteTests(TestCase):
    def setUp(self):
        self.consumer = User.objects.create_user('cust', password='secret123', user_type='consumer')
        self.provider = User.objects.create_user(
            'drv', password='secret123', user_type='provider', service_type='driver', city='Pune')
        DriverProfile.objects.create(user=self.provider, hourly_rate=200, is_verified=True)
        self.client = APIClient()
        self.client.force_authenticate(self.consumer)

    def test_save_list_status_delete(self):
        r = self.client.post('/api/favorites/', {'service': 'drivers', 'provider': self.provider.pk}, format='json')
        self.assertEqual(r.status_code, 201)
        fav_id = r.data['id']
        self.assertEqual(r.data['provider_details']['name'], 'drv')

        r = self.client.get('/api/favorites/')
        self.assertEqual(len(r.data), 1)

        r = self.client.get(f'/api/favorites/status/?provider={self.provider.pk}')
        self.assertTrue(r.data['favorited'])

        r = self.client.delete(f'/api/favorites/{fav_id}/')
        self.assertEqual(r.status_code, 204)
        self.assertEqual(Favorite.objects.count(), 0)

    def test_duplicate_rejected(self):
        self.client.post('/api/favorites/', {'service': 'drivers', 'provider': self.provider.pk}, format='json')
        r = self.client.post('/api/favorites/', {'service': 'drivers', 'provider': self.provider.pk}, format='json')
        self.assertEqual(r.status_code, 400)

    def test_provider_cannot_save(self):
        pc = APIClient()
        pc.force_authenticate(self.provider)
        r = pc.post('/api/favorites/', {'service': 'drivers', 'provider': self.provider.pk}, format='json')
        self.assertEqual(r.status_code, 400)
