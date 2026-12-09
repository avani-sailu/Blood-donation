from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import User
from blood_requests.models import BloodRequest
from bloodconnect.testutils import make_request, make_user
from donors.models import DonorProfile
from notifications.models import Notification

from .models import Report


class AdminPanelTests(TestCase):
    def setUp(self):
        self.admin = make_user(role=User.Role.ADMIN, is_staff=True)
        self.user = make_user(donor=True)
        self.req = make_request(self.user)

    def test_only_admins(self):
        url = reverse('adminpanel:dashboard')
        self.assertEqual(self.client.get(url).status_code, 302)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post(reverse('adminpanel:set_status', args=[self.req.pk]),
                                          {'status': 'Cancelled'}).status_code, 403)
        self.assertEqual(self.client.post(reverse('adminpanel:remove_user', args=[self.user.pk])).status_code, 403)
        self.client.force_login(self.admin)
        resp = self.client.get(url)
        self.assertEqual(resp.context['stats']['users'], 2)
        self.assertEqual(resp.context['stats']['open'], 1)

    def test_set_status_notifies_requester(self):
        self.client.force_login(self.admin)
        self.client.post(reverse('adminpanel:set_status', args=[self.req.pk]), {'status': 'Cancelled'})
        self.req.refresh_from_db()
        self.assertEqual(self.req.status, 'Cancelled')
        self.assertTrue(Notification.objects.filter(user=self.user, type='status_changed').exists())
        self.client.post(reverse('adminpanel:set_status', args=[self.req.pk]), {'status': 'Nonsense'})
        self.req.refresh_from_db()
        self.assertEqual(self.req.status, 'Cancelled')

    def test_remove_user_but_not_admins(self):
        self.client.force_login(self.admin)
        self.client.post(reverse('adminpanel:remove_user', args=[self.admin.pk]))
        self.assertTrue(User.objects.filter(pk=self.admin.pk).exists())
        self.client.post(reverse('adminpanel:remove_user', args=[self.user.pk]))
        self.assertFalse(User.objects.filter(pk=self.user.pk).exists())
        self.assertFalse(BloodRequest.objects.exists())

    def test_donor_availability(self):
        self.client.force_login(self.admin)
        profile = self.user.donor_profile
        self.client.post(reverse('adminpanel:donor_availability', args=[profile.pk]), {'availability': 'Unavailable'})
        self.assertEqual(DonorProfile.objects.get(pk=profile.pk).availability_status, 'Unavailable')

    def test_report_and_resolve(self):
        reporter = make_user()
        self.client.force_login(reporter)
        self.client.post(reverse('adminpanel:report_request', args=[self.req.pk]), {'reason': 'Looks fake'})
        self.client.post(reverse('adminpanel:report_request', args=[self.req.pk]), {'reason': 'Again'})
        self.assertEqual(Report.objects.count(), 1)
        report = Report.objects.get()
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse('adminpanel:dashboard')), 'Looks fake')
        self.client.post(reverse('adminpanel:resolve_report', args=[report.pk]), {'cancel_request': '1'})
        report.refresh_from_db(); self.req.refresh_from_db()
        self.assertEqual((report.status, self.req.status), ('Resolved', 'Cancelled'))

    @override_settings(DEBUG=False)
    def test_reset_demo_disabled_in_production(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.post(reverse('adminpanel:reset_demo')).status_code, 403)
