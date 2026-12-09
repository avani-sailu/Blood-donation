from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from bloodconnect.testutils import make_request, make_user, request_form_data
from donors.models import DonationHistory
from notifications.models import Notification

from . import services
from .models import Acceptance, BloodRequest
from .sample_data import DEMO_EMAILS, load_demo_data

S = BloodRequest.Status


class PagesTests(TestCase):
    def setUp(self):
        self.user = make_user(donor=True)
        self.req = make_request(self.user)

    def test_landing_is_public_and_shows_live_stats(self):
        resp = self.client.get(reverse('blood_requests:home'))
        self.assertContains(resp, 'Donate Blood, <span>Save Lives</span>', html=False)
        self.assertEqual(resp.context['stats'], {'donors': 1, 'requests': 1, 'completed': 0})

    def test_protected_pages_redirect_anonymous(self):
        login = reverse('accounts:login')
        for name, args in [('dashboard', []), ('list', []), ('create', []), ('my_requests', []),
                           ('accepted_requests', []), ('detail', [self.req.pk]), ('edit', [self.req.pk])]:
            url = reverse(f'blood_requests:{name}', args=args)
            with self.subTest(url=url):
                self.assertRedirects(self.client.get(url), f'{login}?next={url}')

    def test_pages_render_for_owner(self):
        self.client.force_login(self.user)
        for name, args in [('dashboard', []), ('list', []), ('create', []), ('my_requests', []),
                           ('accepted_requests', []), ('detail', [self.req.pk]), ('edit', [self.req.pk])]:
            with self.subTest(name=name):
                self.assertEqual(self.client.get(reverse(f'blood_requests:{name}', args=args)).status_code, 200)

    def test_dashboard_stats(self):
        donor = make_user(donor=True)
        services.accept_request(self.req, donor, confirmed_availability=True)
        done = make_request(self.user)
        services.complete_request(done)
        make_request(make_user())  # someone else's
        self.client.force_login(self.user)
        stats = self.client.get(reverse('blood_requests:dashboard')).context['stats']
        self.assertEqual(stats, {'total': 2, 'active': 1, 'interested_donors': 1, 'completed': 1})


class CreateEditTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.client.force_login(self.user)

    def test_create_request_sets_open_and_notifies_matching_donors(self):
        match = make_user(donor=True, blood_group='B+', city='mumbai')
        make_user(donor=True, blood_group='A+', city='Mumbai')            # wrong group
        make_user(donor=True, blood_group='B+', city='Pune')              # wrong city
        make_user(donor=False, blood_group='B+', city='Mumbai')           # not a donor
        resp = self.client.post(reverse('blood_requests:create'), request_form_data())
        self.assertRedirects(resp, reverse('blood_requests:my_requests'))
        req = BloodRequest.objects.get()
        self.assertEqual((req.status, req.requester, req.code), (S.OPEN, self.user, f'REQ-{100 + req.pk}'))
        notes = Notification.objects.filter(type='matching_request')
        self.assertEqual([n.user for n in notes], [match])

    def test_create_validation(self):
        past = (timezone.localdate() - timedelta(days=1)).isoformat()
        cases = [
            (dict(patient_name=''), 'patient_name', 'Patient name is required.'),
            (dict(units='0'), 'units', 'between 1 and 20'),
            (dict(units='50'), 'units', 'between 1 and 20'),
            (dict(required_date=past), 'required_date', 'cannot be in the past'),
            (dict(contact_number='abc'), 'contact_number', 'valid phone number'),
            (dict(blood_group='Z+'), 'blood_group', 'valid choice'),
            (dict(city=''), 'city', 'City is required.'),
        ]
        for override, field, msg in cases:
            with self.subTest(field=field):
                resp = self.client.post(reverse('blood_requests:create'), request_form_data(**override))
                self.assertEqual(resp.status_code, 200)
                self.assertIn(msg, ' '.join(resp.context['form'].errors[field]))
        self.assertFalse(BloodRequest.objects.exists())

    def test_create_form_prefills_contact(self):
        resp = self.client.get(reverse('blood_requests:create'))
        self.assertEqual(resp.context['form'].initial['contact_number'], self.user.phone)

    def test_owner_can_edit_open_request(self):
        req = make_request(self.user)
        resp = self.client.post(reverse('blood_requests:edit', args=[req.pk]),
                                request_form_data(patient_name='Edited'))
        self.assertRedirects(resp, req.get_absolute_url())
        req.refresh_from_db()
        self.assertEqual(req.patient_name, 'Edited')

    def test_cannot_edit_selected_request(self):
        req = make_request(self.user)
        acc = services.accept_request(req, make_user(donor=True), confirmed_availability=True)
        services.select_donor(req, acc)
        resp = self.client.get(reverse('blood_requests:edit', args=[req.pk]))
        self.assertRedirects(resp, req.get_absolute_url())


class FeedTests(TestCase):
    def setUp(self):
        self.user = make_user()
        owner = make_user()
        self.a = make_request(owner, patient_name='Aarav', blood_group='O+', city='Mumbai', urgency='Critical')
        self.b = make_request(owner, patient_name='Meera', blood_group='A+', city='Bangalore', urgency='Urgent',
                              district='Bangalore Urban')
        services.cancel_request(self.b)
        self.client.force_login(self.user)

    def names(self, **params):
        resp = self.client.get(reverse('blood_requests:list'), params)
        return sorted(r.patient_name for r in resp.context['requests'])

    def test_filters(self):
        self.assertEqual(self.names(), ['Aarav', 'Meera'])
        self.assertEqual(self.names(q='meera'), ['Meera'])
        self.assertEqual(self.names(q=self.a.code), ['Aarav'])
        self.assertEqual(self.names(blood_group='O+'), ['Aarav'])
        self.assertEqual(self.names(urgency='Urgent'), ['Meera'])
        self.assertEqual(self.names(status='Cancelled'), ['Meera'])
        self.assertEqual(self.names(city='bang'), ['Meera'])
        self.assertEqual(self.names(district='Bangalore'), ['Meera'])
        self.assertEqual(self.names(blood_group='all', status='bogus'), ['Aarav', 'Meera'])

    def test_accept_button_only_on_accepting_requests(self):
        html = self.client.get(reverse('blood_requests:list')).content.decode()
        self.assertIn(reverse('blood_requests:accept', args=[self.a.pk]), html)
        self.assertNotIn(reverse('blood_requests:accept', args=[self.b.pk]), html)


class AcceptanceWorkflowTests(TestCase):
    def setUp(self):
        self.requester = make_user()
        self.donor = make_user(donor=True)
        self.req = make_request(self.requester)
        self.accept_url = reverse('blood_requests:accept', args=[self.req.pk])

    def accept(self, user, **data):
        self.client.force_login(user)
        return self.client.post(self.accept_url, {'note': 'Can come at 9', 'confirm_eligibility': 'on', **data},
                                follow=True)

    def test_accept_happy_path(self):
        resp = self.accept(self.donor)
        self.assertContains(resp, 'You have accepted this request! Requester notified.')
        acc = Acceptance.objects.get()
        self.assertEqual((acc.donor, acc.status, acc.note), (self.donor, 'Interested', 'Can come at 9'))
        self.req.refresh_from_db()
        self.assertEqual(self.req.status, S.DONOR_INTERESTED)
        self.assertTrue(Notification.objects.filter(user=self.requester, type='donor_accepted').exists())

    def test_accept_rules(self):
        cases = [
            (self.requester, {}, 'You cannot accept your own blood request.'),
            (make_user(donor=False), {}, 'Only registered donors can accept requests.'),
            (self.donor, {'confirm_eligibility': ''}, 'Please confirm medical eligibility.'),
        ]
        for user, data, msg in cases:
            with self.subTest(msg=msg):
                self.assertContains(self.accept(user, **data), msg)
        self.assertFalse(Acceptance.objects.exists())

    def test_duplicate_acceptance_blocked(self):
        self.accept(self.donor)
        self.assertContains(self.accept(self.donor), 'You have already accepted this request.')
        self.assertEqual(Acceptance.objects.count(), 1)

    def test_inactive_request_blocked(self):
        services.cancel_request(self.req)
        self.assertContains(self.accept(self.donor), 'no longer accepting')

    def test_accept_is_post_only(self):
        self.client.force_login(self.donor)
        self.assertEqual(self.client.get(self.accept_url).status_code, 405)

    def test_multiple_donors_then_select_one(self):
        other = make_user(donor=True)
        self.accept(self.donor)
        self.accept(other)
        a1, a2 = Acceptance.objects.order_by('pk')
        self.client.force_login(self.requester)
        resp = self.client.post(reverse('blood_requests:select_donor', args=[self.req.pk, a1.pk]))
        self.assertRedirects(resp, self.req.get_absolute_url())
        a1.refresh_from_db(); a2.refresh_from_db(); self.req.refresh_from_db()
        self.assertEqual((a1.status, a2.status), ('Selected', 'Not Selected'))
        self.assertEqual((self.req.status, self.req.selected_donor), (S.DONOR_SELECTED, self.donor))
        self.assertTrue(Notification.objects.filter(user=self.donor, type='requester_selected').exists())
        self.assertTrue(Notification.objects.filter(user=other, title='Another Donor Was Selected').exists())

    def test_reselect_before_in_progress(self):
        other = make_user(donor=True)
        a1 = services.accept_request(self.req, self.donor, confirmed_availability=True)
        a2 = services.accept_request(self.req, other, confirmed_availability=True)
        services.select_donor(self.req, a1)
        services.select_donor(self.req, a2)
        a1.refresh_from_db()
        self.assertEqual((a1.status, self.req.selected_donor), ('Not Selected', other))
        services.start_progress(self.req)
        with self.assertRaises(services.WorkflowError):
            services.select_donor(self.req, a1)

    def test_in_progress_requires_selected_donor(self):
        self.client.force_login(self.requester)
        resp = self.client.post(reverse('blood_requests:start_progress', args=[self.req.pk]), follow=True)
        self.assertContains(resp, 'Select a donor before moving the request to In Progress.')

    def test_complete_records_donation_history(self):
        acc = services.accept_request(self.req, self.donor, confirmed_availability=True)
        services.select_donor(self.req, acc)
        services.start_progress(self.req)
        self.client.force_login(self.requester)
        self.client.post(reverse('blood_requests:complete', args=[self.req.pk]))
        self.req.refresh_from_db(); acc.refresh_from_db()
        self.assertEqual((self.req.status, acc.status), (S.COMPLETED, 'Completed'))
        history = DonationHistory.objects.get()
        self.assertEqual((history.donor, history.request), (self.donor, self.req))
        self.assertEqual(self.donor.donor_profile.__class__.objects.get(user=self.donor).total_donations, 1)
        self.assertTrue(Notification.objects.filter(user=self.donor, type='request_completed').exists())

    def test_cancel_notifies_donors_and_blocks_completion(self):
        services.accept_request(self.req, self.donor, confirmed_availability=True)
        self.client.force_login(self.requester)
        self.client.post(reverse('blood_requests:cancel', args=[self.req.pk]))
        self.req.refresh_from_db()
        self.assertEqual(self.req.status, S.CANCELLED)
        self.assertTrue(Notification.objects.filter(user=self.donor, title='Request Cancelled').exists())
        resp = self.client.post(reverse('blood_requests:complete', args=[self.req.pk]), follow=True)
        self.assertContains(resp, 'already closed')

    def test_withdraw_selected_donor_reopens_selection(self):
        other = make_user(donor=True)
        a1 = services.accept_request(self.req, self.donor, confirmed_availability=True)
        services.accept_request(self.req, other, confirmed_availability=True)
        services.select_donor(self.req, a1)
        self.client.force_login(self.donor)
        self.client.post(reverse('blood_requests:withdraw', args=[a1.pk]))
        a1.refresh_from_db(); self.req.refresh_from_db()
        self.assertEqual(a1.status, 'Withdrawn')
        self.assertEqual((self.req.status, self.req.selected_donor), (S.DONOR_INTERESTED, None))
        self.assertEqual(Acceptance.objects.get(donor=other).status, 'Interested')

    def test_withdraw_last_donor_reopens_request_and_allows_reaccept(self):
        acc = services.accept_request(self.req, self.donor, confirmed_availability=True)
        services.withdraw_acceptance(acc)
        self.req.refresh_from_db()
        self.assertEqual(self.req.status, S.OPEN)
        services.accept_request(self.req, self.donor, confirmed_availability=True)
        self.assertEqual(Acceptance.objects.get().status, 'Interested')


class OwnershipTests(TestCase):
    """Requester-only actions on someone else's request return 404 and change nothing."""

    def setUp(self):
        self.owner = make_user()
        self.intruder = make_user(donor=True)
        self.donor = make_user(donor=True)
        self.req = make_request(self.owner)
        self.acc = services.accept_request(self.req, self.donor, confirmed_availability=True)
        self.client.force_login(self.intruder)

    def test_owner_actions_404(self):
        for name, args in [('edit', [self.req.pk]), ('complete', [self.req.pk]), ('cancel', [self.req.pk]),
                           ('start_progress', [self.req.pk]), ('select_donor', [self.req.pk, self.acc.pk])]:
            with self.subTest(name=name):
                url = reverse(f'blood_requests:{name}', args=args)
                resp = self.client.post(url) if name != 'edit' else self.client.get(url)
                self.assertEqual(resp.status_code, 404)
        self.req.refresh_from_db()
        self.assertEqual(self.req.status, S.DONOR_INTERESTED)

    def test_cannot_withdraw_someone_elses_acceptance(self):
        resp = self.client.post(reverse('blood_requests:withdraw', args=[self.acc.pk]))
        self.assertEqual(resp.status_code, 404)
        self.acc.refresh_from_db()
        self.assertEqual(self.acc.status, 'Interested')

    def test_detail_hides_contact_and_donor_list_from_strangers(self):
        resp = self.client.get(self.req.get_absolute_url())
        self.assertNotContains(resp, self.req.contact_number)
        self.assertNotContains(resp, self.donor.full_name)
        self.client.force_login(self.owner)
        resp = self.client.get(self.req.get_absolute_url())
        self.assertContains(resp, self.donor.full_name)
        self.client.force_login(self.donor)
        self.assertContains(self.client.get(self.req.get_absolute_url()), self.req.contact_number)


class ListsTests(TestCase):
    def test_my_requests_only_mine_with_tabs(self):
        me, other = make_user(), make_user()
        mine = make_request(me, patient_name='Mine')
        make_request(other, patient_name='Theirs')
        done = make_request(me, patient_name='Done')
        services.complete_request(done)
        self.client.force_login(me)
        resp = self.client.get(reverse('blood_requests:my_requests'))
        self.assertEqual({r.patient_name for r in resp.context['requests']}, {'Mine', 'Done'})
        resp = self.client.get(reverse('blood_requests:my_requests'), {'tab': 'completed'})
        self.assertEqual([r.patient_name for r in resp.context['requests']], ['Done'])
        resp = self.client.get(reverse('blood_requests:my_requests'), {'tab': 'open'})
        self.assertEqual([r.pk for r in resp.context['requests']], [mine.pk])

    def test_accepted_requests_lists_my_acceptances(self):
        donor = make_user(donor=True)
        req = make_request(make_user(), patient_name='Helped')
        make_request(make_user(), patient_name='Ignored')
        services.accept_request(req, donor, confirmed_availability=True)
        self.client.force_login(donor)
        resp = self.client.get(reverse('blood_requests:accepted_requests'))
        self.assertEqual([a.request.patient_name for a in resp.context['acceptances']], ['Helped'])


class SeedTests(TestCase):
    def test_load_demo_data_matches_prototype_states(self):
        users = load_demo_data()
        statuses = sorted(BloodRequest.objects.values_list('status', flat=True))
        self.assertEqual(statuses, sorted(['Donor Interested', 'Open', 'Donor Selected', 'Open',
                                           'In Progress', 'Completed']))
        self.assertTrue(users['admin'].is_platform_admin)
        self.assertTrue(users['john'].check_password('Demo@1234'))
        self.assertTrue(Notification.objects.filter(user=users['john'], is_read=False).exists())
        self.assertTrue(Notification.objects.filter(user=users['john'], is_read=True).exists())
        # Idempotent without --reset, recreated with it.
        load_demo_data()
        self.assertEqual(BloodRequest.objects.count(), 6)
        load_demo_data(reset=True)
        self.assertEqual(BloodRequest.objects.count(), 6)
        self.assertEqual(len(DEMO_EMAILS), 6)
