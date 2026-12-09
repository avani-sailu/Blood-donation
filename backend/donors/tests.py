import json
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from bloodconnect.testutils import make_user

from .models import DonationInterest, DonorProfile


class FindDonorsTests(TestCase):
    def setUp(self):
        self.viewer = make_user()
        self.a = make_user(donor=True, full_name='Sarah Jenkins', blood_group='A+', city='Mumbai',
                           state='Maharashtra', district='Mumbai City')
        self.b = make_user(donor=True, full_name='David Miller', blood_group='B+', city='Bangalore',
                           state='Karnataka', district='Bangalore Urban')
        DonorProfile.objects.filter(user=self.b).update(availability_status='Unavailable')
        self.client.force_login(self.viewer)

    def names(self, **params):
        resp = self.client.get(reverse('donors:find'), params)
        return sorted(d.user.full_name for d in resp.context['donors'])

    def test_requires_login(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse('donors:find')).status_code, 302)

    def test_filters(self):
        self.assertEqual(self.names(), ['David Miller', 'Sarah Jenkins'])
        self.assertEqual(self.names(blood_group='A+'), ['Sarah Jenkins'])
        self.assertEqual(self.names(availability='Available'), ['Sarah Jenkins'])
        self.assertEqual(self.names(state='karnataka'), ['David Miller'])
        self.assertEqual(self.names(district='City'), ['Sarah Jenkins'])
        self.assertEqual(self.names(city='bang'), ['David Miller'])
        self.assertEqual(self.names(q='sarah'), ['Sarah Jenkins'])

    def test_map_data_has_no_contact_details(self):
        resp = self.client.get(reverse('donors:find'))
        html = resp.content.decode()
        start = html.index('id="donor-map-data"')
        payload = json.loads(html[html.index('>', start) + 1:html.index('</script>', start)])
        self.assertEqual({p['name'] for p in payload}, {'Sarah', 'David'})
        self.assertNotIn(self.a.email, html)
        self.assertNotIn(self.a.phone, html)

    def test_donor_profile_page(self):
        resp = self.client.get(reverse('donors:profile', args=[self.a.donor_profile.pk]))
        self.assertContains(resp, 'Sarah Jenkins')
        self.assertNotContains(resp, self.a.phone)
        self.assertEqual(self.client.get(reverse('donors:profile', args=[9999])).status_code, 404)


class DonationInterestTests(TestCase):
    url = reverse('donors:interest')

    def setUp(self):
        self.user = make_user(donor=True)
        self.client.force_login(self.user)

    def test_publish_post(self):
        date = (timezone.localdate() + timedelta(days=3)).isoformat()
        resp = self.client.post(self.url, {'blood_group': 'O+', 'preferred_location': 'Andheri',
                                           'availability_date': date, 'contact_preference': 'Any channel',
                                           'additional_info': 'Weekends'})
        self.assertRedirects(resp, self.url)
        post = DonationInterest.objects.get()
        self.assertEqual((post.user, post.city), (self.user, 'Mumbai'))
        self.assertContains(self.client.get(self.url), 'Andheri')

    def test_validation(self):
        past = (timezone.localdate() - timedelta(days=1)).isoformat()
        resp = self.client.post(self.url, {'blood_group': 'O+', 'preferred_location': '',
                                           'availability_date': past, 'contact_preference': 'Any channel'})
        form = resp.context['form']
        self.assertIn('Preferred location is required.', form.errors['preferred_location'])
        self.assertIn('Availability date cannot be in the past.', form.errors['availability_date'])

    def test_expired_posts_hidden_and_removable(self):
        today = timezone.localdate()
        DonationInterest.objects.create(user=self.user, blood_group='O+', preferred_location='Old place',
                                        availability_date=today - timedelta(days=2))
        other = make_user(donor=True)
        DonationInterest.objects.create(user=other, blood_group='O+', preferred_location='Other old',
                                        availability_date=today - timedelta(days=2))
        resp = self.client.get(self.url)
        self.assertNotContains(resp, 'Old place')
        self.assertEqual(len(resp.context['my_expired']), 1)
        self.client.post(reverse('donors:remove_expired'))
        self.assertEqual(list(DonationInterest.objects.values_list('user', flat=True)), [other.pk])

    def test_cannot_delete_someone_elses_post(self):
        other = make_user(donor=True)
        post = DonationInterest.objects.create(user=other, blood_group='O+', preferred_location='X',
                                               availability_date=timezone.localdate())
        self.assertEqual(self.client.post(reverse('donors:delete_interest', args=[post.pk])).status_code, 404)
        self.assertTrue(DonationInterest.objects.filter(pk=post.pk).exists())
        mine = DonationInterest.objects.create(user=self.user, blood_group='O+', preferred_location='Y',
                                               availability_date=timezone.localdate())
        self.client.post(reverse('donors:delete_interest', args=[mine.pk]))
        self.assertFalse(DonationInterest.objects.filter(pk=mine.pk).exists())
