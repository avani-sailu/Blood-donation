from django.test import TestCase
from django.urls import reverse

from blood_requests import services as req_services
from bloodconnect.testutils import make_request, make_user
from notifications.models import Notification

from . import services
from .models import Conversation, Message


class StartConversationTests(TestCase):
    def setUp(self):
        self.requester = make_user()
        self.donor = make_user(donor=True)
        self.req = make_request(self.requester)

    def start(self, user, other, req=None):
        self.client.force_login(user)
        data = {'user_id': other.pk}
        if req:
            data['request_id'] = req.pk
        return self.client.post(reverse('messaging:start'), data, follow=True)

    def test_request_chat_requires_acceptance(self):
        resp = self.start(self.requester, self.donor, self.req)
        self.assertContains(resp, 'Messaging opens once the donor has accepted this request.')
        self.assertFalse(Conversation.objects.exists())
        req_services.accept_request(self.req, self.donor, confirmed_availability=True)
        resp = self.start(self.donor, self.requester, self.req)
        conv = Conversation.objects.get()
        self.assertEqual((conv.requester, conv.donor, conv.request), (self.requester, self.donor, self.req))
        self.assertEqual(resp.context['active'], conv)
        # Starting again from the other side reuses the same conversation.
        self.start(self.requester, self.donor, self.req)
        self.assertEqual(Conversation.objects.count(), 1)

    def test_strangers_cannot_chat_about_a_request(self):
        stranger = make_user(donor=True)
        resp = self.start(stranger, self.donor, self.req)
        self.assertContains(resp, 'Only the requester and donors who accepted this request can chat about it.')

    def test_direct_contact_only_with_donors(self):
        self.start(self.requester, self.donor)
        self.assertEqual(Conversation.objects.count(), 1)
        self.start(self.requester, self.donor)  # reused
        self.assertEqual(Conversation.objects.count(), 1)
        resp = self.start(self.donor, make_user(donor=False))
        # The donor may contact a non-donor (the donor is the consenting party)…
        self.assertEqual(Conversation.objects.count(), 2)
        # …but two non-donors can't open a direct chat.
        resp = self.start(make_user(), make_user())
        self.assertContains(resp, 'only start a direct conversation with a registered donor')

    def test_cannot_message_yourself(self):
        self.assertContains(self.start(self.donor, self.donor), 'You cannot message yourself.')


class MessagingTests(TestCase):
    def setUp(self):
        self.requester = make_user()
        self.donor = make_user(donor=True)
        self.conv = services.start_conversation(self.requester, self.donor)
        self.send_url = reverse('messaging:send', args=[self.conv.pk])

    def test_send_json_and_notification(self):
        self.client.force_login(self.requester)
        resp = self.client.post(self.send_url, {'content': 'Hello <b>there</b>'},
                                HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        data = resp.json()['message']
        self.assertEqual((data['content'], data['mine']), ('Hello <b>there</b>', True))
        self.assertEqual(Notification.objects.filter(user=self.donor, type='new_message').count(), 1)
        # A second message doesn't pile up another unread notification.
        self.client.post(self.send_url, {'content': 'Again'}, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(Notification.objects.filter(user=self.donor, type='new_message').count(), 1)

    def test_message_html_is_escaped_in_page(self):
        services.send_message(self.conv, self.requester, '<script>alert(1)</script>')
        self.client.force_login(self.donor)
        resp = self.client.get(reverse('messaging:inbox'))
        self.assertContains(resp, '&lt;script&gt;alert(1)&lt;/script&gt;')

    def test_send_fallback_and_empty_message(self):
        self.client.force_login(self.requester)
        self.assertRedirects(self.client.post(self.send_url, {'content': 'Hi'}), self.conv.get_absolute_url())
        resp = self.client.post(self.send_url, {'content': '   '}, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(Message.objects.count(), 1)

    def test_opening_conversation_marks_incoming_read(self):
        services.send_message(self.conv, self.requester, 'Hi')
        self.client.force_login(self.donor)
        self.assertEqual(self.client.get(reverse('blood_requests:dashboard')).context['unread_messages_count'], 1)
        self.client.get(self.conv.get_absolute_url())
        self.assertFalse(Message.objects.filter(is_read=False).exists())

    def test_poll_returns_new_messages_only(self):
        m1 = services.send_message(self.conv, self.requester, 'One')
        services.send_message(self.conv, self.requester, 'Two')
        self.client.force_login(self.donor)
        resp = self.client.get(reverse('messaging:poll', args=[self.conv.pk]), {'after': m1.pk})
        self.assertEqual([m['content'] for m in resp.json()['messages']], ['Two'])

    def test_outsiders_get_404(self):
        outsider = make_user(donor=True)
        services.send_message(self.conv, self.requester, 'Private')
        self.client.force_login(outsider)
        self.assertEqual(self.client.get(reverse('messaging:inbox'), {'c': self.conv.pk}).status_code, 404)
        self.assertEqual(self.client.post(self.send_url, {'content': 'x'}).status_code, 404)
        self.assertEqual(self.client.get(reverse('messaging:poll', args=[self.conv.pk])).status_code, 404)
        self.assertNotContains(self.client.get(reverse('messaging:inbox')), 'Private')
        self.assertEqual(Message.objects.count(), 1)

    def test_inbox_handles_garbage_ids(self):
        self.client.force_login(self.requester)
        self.assertEqual(self.client.get(reverse('messaging:inbox'), {'c': 'abc'}).status_code, 200)
        self.assertEqual(self.client.post(reverse('messaging:start'), {'user_id': 'x'}).status_code, 404)
