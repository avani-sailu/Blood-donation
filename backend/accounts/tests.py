from django.contrib.auth import SESSION_KEY
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from bloodconnect.testutils import PASSWORD, make_user
from donors.models import DonorProfile

from .models import User


def signup_data(**extra):
    data = dict(full_name='Rahul Sharma', email='rahul@example.com', phone='+91 98765 11111',
                password='Blood#Group9', confirm_password='Blood#Group9', date_of_birth='1995-04-10',
                gender='Male', blood_group='A+', state='Maharashtra', district='Pune', city='Pune',
                address='FC Road', is_donor='on')
    data.update(extra)
    return data


class SignupTests(TestCase):
    url = reverse('accounts:signup')

    def test_page_renders(self):
        self.assertContains(self.client.get(self.url), 'Create BloodConnect Account')

    def test_signup_creates_donor_and_logs_in(self):
        resp = self.client.post(self.url, signup_data())
        self.assertRedirects(resp, reverse('blood_requests:dashboard'))
        user = User.objects.get(email='rahul@example.com')
        self.assertTrue(user.check_password('Blood#Group9'))
        self.assertEqual(user.role, User.Role.DONOR)
        self.assertTrue(DonorProfile.objects.filter(user=user).exists())
        self.assertEqual(int(self.client.session[SESSION_KEY]), user.pk)

    def test_signup_without_donor_checkbox(self):
        data = signup_data()
        data.pop('is_donor')
        self.client.post(self.url, data)
        user = User.objects.get(email='rahul@example.com')
        self.assertFalse(hasattr(user, 'donor_profile'))
        self.assertEqual(user.role, User.Role.USER)

    def test_email_is_lowercased(self):
        self.client.post(self.url, signup_data(email='Rahul@Example.COM'))
        self.assertTrue(User.objects.filter(email='rahul@example.com').exists())

    def test_validation_messages(self):
        make_user(email='taken@example.com', phone='+91 90000 99999')
        cases = [
            (dict(confirm_password='Different#1'), 'confirm_password', 'Passwords do not match.'),
            (dict(email='taken@example.com'), 'email', 'An account with this email already exists.'),
            (dict(email='not-an-email'), 'email', 'Please enter a valid email address.'),
            (dict(phone='12345'), 'phone', 'Please enter a valid phone number (10–13 digits).'),
            (dict(phone='+91 90000 99999'), 'phone', 'An account with this phone number already exists.'),
            (dict(password='abc', confirm_password='abc'), 'password', 'at least 6 characters'),
            (dict(password='password', confirm_password='password'), 'password', 'too common'),
            (dict(full_name=''), 'full_name', 'Full name is required.'),
            (dict(blood_group=''), 'blood_group', 'Please select your blood group.'),
            (dict(date_of_birth='2099-01-01'), 'date_of_birth', 'Date of birth must be in the past.'),
            (dict(date_of_birth='2015-01-01'), 'is_donor', 'at least 18 years old'),
        ]
        for override, field, msg in cases:
            with self.subTest(field=field, msg=msg):
                resp = self.client.post(self.url, signup_data(**override))
                self.assertEqual(resp.status_code, 200)
                self.assertIn(msg, ' '.join(resp.context['form'].errors[field]))
        self.assertEqual(User.objects.count(), 1)


class LoginTests(TestCase):
    url = reverse('accounts:login')

    def setUp(self):
        self.user = make_user(email='john@example.com', phone='+91 98765 43210')

    def test_login_with_email(self):
        resp = self.client.post(self.url, {'identifier': 'JOHN@example.com', 'password': PASSWORD,
                                           'remember_me': 'on'})
        self.assertRedirects(resp, reverse('blood_requests:dashboard'))
        self.assertFalse(self.client.session.get_expire_at_browser_close())

    def test_login_with_phone_in_any_format(self):
        for phone in ('+91 98765 43210', '+919876543210', '9876543210'):
            with self.subTest(phone=phone):
                self.client.logout()
                resp = self.client.post(self.url, {'identifier': phone, 'password': PASSWORD})
                self.assertEqual(resp.status_code, 302)

    def test_bad_password(self):
        resp = self.client.post(self.url, {'identifier': 'john@example.com', 'password': 'nope'})
        self.assertContains(resp, 'Invalid email/phone or password. Please try again.')
        self.assertNotIn(SESSION_KEY, self.client.session)

    def test_remember_me_off_expires_at_browser_close(self):
        self.client.post(self.url, {'identifier': 'john@example.com', 'password': PASSWORD})
        self.assertTrue(self.client.session.get_expire_at_browser_close())

    def test_safe_and_unsafe_next(self):
        resp = self.client.post(self.url, {'identifier': 'john@example.com', 'password': PASSWORD,
                                           'next': '/requests/mine/'})
        self.assertRedirects(resp, '/requests/mine/')
        self.client.logout()
        resp = self.client.post(self.url, {'identifier': 'john@example.com', 'password': PASSWORD,
                                           'next': 'https://evil.example.com/'})
        self.assertRedirects(resp, reverse('blood_requests:dashboard'))

    def test_admin_goes_to_admin_dashboard(self):
        make_user(email='admin@example.com', role=User.Role.ADMIN, is_staff=True)
        resp = self.client.post(self.url, {'identifier': 'admin@example.com', 'password': PASSWORD})
        self.assertRedirects(resp, reverse('adminpanel:dashboard'))

    def test_inactive_user_cannot_login(self):
        self.user.is_active = False
        self.user.save()
        resp = self.client.post(self.url, {'identifier': 'john@example.com', 'password': PASSWORD})
        self.assertEqual(resp.status_code, 200)

    @override_settings(DEBUG=True)
    def test_demo_buttons_only_in_debug(self):
        self.assertContains(self.client.get(self.url), 'data-demo-email')

    def test_demo_buttons_hidden_without_debug(self):
        self.assertNotContains(self.client.get(self.url), 'data-demo-email')


class LogoutTests(TestCase):
    def test_logout_requires_post(self):
        self.client.force_login(make_user())
        self.assertEqual(self.client.get(reverse('accounts:logout')).status_code, 405)
        resp = self.client.post(reverse('accounts:logout'))
        self.assertRedirects(resp, reverse('blood_requests:home'))
        self.assertNotIn(SESSION_KEY, self.client.session)


class PasswordResetTests(TestCase):
    def test_reset_sends_email_with_link(self):
        user = make_user(email='reset@example.com')
        resp = self.client.post(reverse('password_reset'), {'email': 'reset@example.com'})
        self.assertRedirects(resp, reverse('password_reset_done'))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('/password-reset/', mail.outbox[0].body)
        self.assertIn(user.full_name, mail.outbox[0].body)

    def test_full_reset_flow(self):
        user = make_user(email='reset@example.com')
        self.client.post(reverse('password_reset'), {'email': 'reset@example.com'})
        link = [line for line in mail.outbox[0].body.splitlines() if '/password-reset/' in line][0]
        path = link.split('testserver', 1)[1]
        resp = self.client.get(path, follow=True)
        self.assertTrue(resp.context['validlink'])
        resp = self.client.post(resp.redirect_chain[-1][0],
                                {'new_password1': 'Brand#New42', 'new_password2': 'Brand#New42'})
        self.assertRedirects(resp, reverse('password_reset_complete'))
        user.refresh_from_db()
        self.assertTrue(user.check_password('Brand#New42'))

    def test_bad_link(self):
        resp = self.client.get(reverse('password_reset_confirm', args=['xx', 'bad-token']))
        self.assertContains(resp, 'invalid')


class ProfileTests(TestCase):
    url = reverse('accounts:profile')

    def setUp(self):
        self.user = make_user()
        self.client.force_login(self.user)

    def profile_data(self, **extra):
        data = dict(action='profile', full_name='New Name', phone='+91 91111 22222', blood_group='B-',
                    state='Karnataka', district='Bangalore Urban', city='Bangalore', address='MG Road')
        data.update(extra)
        return data

    def test_requires_login(self):
        self.client.logout()
        self.assertRedirects(self.client.get(self.url), f"{reverse('accounts:login')}?next={self.url}")

    def test_edit_profile(self):
        resp = self.client.post(self.url, self.profile_data())
        self.assertRedirects(resp, self.url)
        self.user.refresh_from_db()
        self.assertEqual((self.user.full_name, self.user.city, self.user.blood_group), ('New Name', 'Bangalore', 'B-'))

    def test_availability_checkbox_registers_donor_and_toggles(self):
        self.client.post(self.url, self.profile_data(is_available='on'))
        profile = DonorProfile.objects.get(user=self.user)
        self.assertTrue(profile.is_available)
        self.client.post(self.url, self.profile_data())
        profile.refresh_from_db()
        self.assertFalse(profile.is_available)

    def test_invalid_phone_keeps_old_values(self):
        resp = self.client.post(self.url, self.profile_data(phone='abc', full_name='Changed'))
        self.assertEqual(resp.status_code, 200)
        self.user.refresh_from_db()
        self.assertNotEqual(self.user.full_name, 'Changed')

    def test_change_password_keeps_session(self):
        resp = self.client.post(self.url, {'action': 'password', 'old_password': PASSWORD,
                                           'new_password1': 'Another#Pass7', 'new_password2': 'Another#Pass7'})
        self.assertRedirects(resp, self.url)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('Another#Pass7'))
        self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_wrong_current_password(self):
        resp = self.client.post(self.url, {'action': 'password', 'old_password': 'wrong',
                                           'new_password1': 'Another#Pass7', 'new_password2': 'Another#Pass7'})
        self.assertContains(resp, 'Your old password was entered incorrectly')

    def test_avatar_upload_rejects_non_images(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        bad = SimpleUploadedFile('x.txt', b'hello', content_type='text/plain')
        resp = self.client.post(self.url, {**self.profile_data(), 'avatar': bad})
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.context['profile_form'].errors.get('avatar'))


import io  # noqa: E402
import shutil  # noqa: E402
import tempfile  # noqa: E402

from django.core.files.uploadedfile import SimpleUploadedFile  # noqa: E402
from PIL import Image  # noqa: E402

TEMP_MEDIA = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class AvatarUploadTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def test_png_avatar_is_saved(self):
        user = make_user()
        self.client.force_login(user)
        buf = io.BytesIO()
        Image.new('RGB', (10, 10), 'red').save(buf, 'PNG')
        png = SimpleUploadedFile('me.png', buf.getvalue(), content_type='image/png')
        resp = self.client.post(reverse('accounts:profile'), {
            'action': 'profile', 'full_name': user.full_name, 'phone': user.phone, 'blood_group': 'O+',
            'state': '', 'district': '', 'city': 'Mumbai', 'address': '', 'avatar': png})
        self.assertEqual(resp.status_code, 302)
        user.refresh_from_db()
        self.assertTrue(user.avatar.name.startswith('avatars/'))
        self.assertContains(self.client.get(reverse('blood_requests:dashboard')), user.avatar.url)
