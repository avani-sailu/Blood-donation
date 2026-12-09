from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend

from .models import normalize_phone


class EmailOrPhoneBackend(ModelBackend):
    """Authenticate with an email address or a phone number (PRD Module 3)."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        identifier = (username or kwargs.get('email') or '').strip()
        if not identifier or password is None:
            return None
        User = get_user_model()
        if '@' in identifier:
            user = User.objects.filter(email__iexact=identifier).first()
        else:
            phone = normalize_phone(identifier)
            user = User.objects.filter(phone_normalized=phone).first() if phone else None
            if user is None and phone and not phone.startswith('+'):
                # "9876543210" should match "+91 98765 43210"
                user = User.objects.filter(phone_normalized__endswith=phone).first() if len(phone) >= 10 else None
        if user is None:
            User().set_password(password)  # same timing as a real check
            return None
        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
