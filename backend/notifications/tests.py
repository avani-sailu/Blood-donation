from django.test import TestCase
from django.urls import reverse

from bloodconnect.testutils import make_user

from .models import Notification
from .services import notify


class NotificationTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.other = make_user()
        self.mine = notify(self.user, 'general', 'Hello', 'Body', link='/dashboard/')
        self.theirs = notify(self.other, 'general', 'Secret', 'Not yours')
        self.client.force_login(self.user)

    def test_list_shows_only_mine_and_unread_count(self):
        resp = self.client.get(reverse('notifications:list'))
        self.assertEqual(list(resp.context['notifications']), [self.mine])
        self.assertEqual(resp.context['unread_notifications_count'], 1)
        self.assertNotContains(resp, 'Secret')

    def test_mark_read_json_and_form(self):
        resp = self.client.post(reverse('notifications:mark_read', args=[self.mine.pk]),
                                HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(resp.json(), {'ok': True, 'unread': 0})
        self.mine.refresh_from_db()
        self.assertTrue(self.mine.is_read)
        n2 = notify(self.user, 'general', 'Two', 'x')
        self.assertRedirects(self.client.post(reverse('notifications:mark_read', args=[n2.pk])),
                             reverse('notifications:list'))

    def test_mark_all_read(self):
        notify(self.user, 'general', 'Two', 'x')
        self.client.post(reverse('notifications:mark_all_read'))
        self.assertFalse(Notification.objects.filter(user=self.user, is_read=False).exists())
        self.assertFalse(Notification.objects.get(pk=self.theirs.pk).is_read)

    def test_open_marks_read_and_redirects(self):
        resp = self.client.post(reverse('notifications:open', args=[self.mine.pk]))
        self.assertRedirects(resp, '/dashboard/')
        self.mine.refresh_from_db()
        self.assertTrue(self.mine.is_read)

    def test_open_ignores_external_links(self):
        bad = notify(self.user, 'general', 'x', 'y', link='https://evil.example.com/')
        self.assertRedirects(self.client.post(reverse('notifications:open', args=[bad.pk])),
                             reverse('notifications:list'))

    def test_delete(self):
        self.client.post(reverse('notifications:delete', args=[self.mine.pk]))
        self.assertFalse(Notification.objects.filter(pk=self.mine.pk).exists())

    def test_other_users_notifications_404(self):
        for name in ('mark_read', 'delete', 'open'):
            with self.subTest(name=name):
                resp = self.client.post(reverse(f'notifications:{name}', args=[self.theirs.pk]))
                self.assertEqual(resp.status_code, 404)
        self.assertTrue(Notification.objects.filter(pk=self.theirs.pk, is_read=False).exists())

    def test_state_changes_are_post_only(self):
        self.assertEqual(self.client.get(reverse('notifications:delete', args=[self.mine.pk])).status_code, 405)
