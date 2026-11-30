from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from drivers.models import DriverProfile

User = get_user_model()


class AnalyticsAccessTests(TestCase):
    def setUp(self):
        self.consumer = User.objects.create_user('cust', password='secret123', user_type='consumer')
        self.staff = User.objects.create_superuser('admin', 'a@a.com', 'admin123')
        DriverProfile.objects.create(user=User.objects.create_user(
            'drv', password='secret123', user_type='provider', service_type='driver'), hourly_rate=200)

    def test_staff_can_view_overview(self):
        c = APIClient()
        c.force_authenticate(self.staff)
        r = c.get('/api/analytics/overview/')
        self.assertEqual(r.status_code, 200)
        self.assertIn('kpis', r.data)
        self.assertIn('revenue_trend', r.data)
        self.assertIn('bookings_by_service', r.data)
        self.assertEqual(r.data['kpis']['providers'], 1)

    def test_non_staff_forbidden(self):
        c = APIClient()
        c.force_authenticate(self.consumer)
        r = c.get('/api/analytics/overview/')
        self.assertEqual(r.status_code, 403)

    def test_anonymous_forbidden(self):
        r = APIClient().get('/api/analytics/overview/')
        self.assertIn(r.status_code, (401, 403))


class ProviderSearchTests(TestCase):
    def setUp(self):
        self.pune = User.objects.create_user(
            'pune_drv', password='secret123', user_type='provider', service_type='driver', city='Pune')
        self.delhi = User.objects.create_user(
            'delhi_drv', password='secret123', user_type='provider', service_type='driver', city='Delhi')
        DriverProfile.objects.create(user=self.pune, hourly_rate=100, bio='Fast and safe', avg_rating=4.5,
                                     latitude=18.5204, longitude=73.8567)
        DriverProfile.objects.create(user=self.delhi, hourly_rate=400, bio='Luxury rides', avg_rating=3.0,
                                     latitude=28.6139, longitude=77.2090)
        self.client = APIClient()

    @staticmethod
    def _results(r):
        return r.data['results'] if isinstance(r.data, dict) else r.data

    def test_search_by_bio(self):
        r = self.client.get('/api/drivers/providers/?search=luxury')
        rows = self._results(r)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['user_details']['username'], 'delhi_drv')

    def test_filter_by_max_price(self):
        rows = self._results(self.client.get('/api/drivers/providers/?max_price=200'))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['user_details']['city'], 'Pune')

    def test_filter_by_min_rating(self):
        rows = self._results(self.client.get('/api/drivers/providers/?min_rating=4'))
        self.assertEqual(len(rows), 1)

    def test_ordering_price_desc(self):
        rows = self._results(self.client.get('/api/drivers/providers/?ordering=price_desc'))
        self.assertEqual(rows[0]['user_details']['city'], 'Delhi')

    def test_near_me_returns_distance_and_sorts(self):
        r = self.client.get('/api/drivers/providers/?lat=18.52&lng=73.85&radius_km=50')
        rows = self._results(r)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['user_details']['city'], 'Pune')
        self.assertIsNotNone(rows[0]['distance_km'])
