import re
from datetime import date

from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models

from bloodconnect.choices import BloodGroup


def normalize_phone(value):
    """Digits only, with a leading + kept, so "+91 98765 43210" == "+919876543210"."""
    value = (value or '').strip()
    digits = re.sub(r'\D', '', value)
    return ('+' + digits) if value.startswith('+') else digits


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **extra):
        if not email:
            raise ValueError('An email address is required.')
        user = self.model(email=self.normalize_email(email).lower(), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra):
        extra.setdefault('is_staff', False)
        extra.setdefault('is_superuser', False)
        return self._create_user(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra.setdefault('is_staff', True)
        extra.setdefault('is_superuser', True)
        extra.setdefault('role', User.Role.ADMIN)
        return self._create_user(email, password, **extra)


class User(AbstractUser):
    """A BloodConnect account. Logs in with email (or phone); every user can request blood,
    and users with a DonorProfile can also accept requests."""

    class Role(models.TextChoices):
        USER = 'user', 'Requester & Donor'
        DONOR = 'donor', 'Registered Donor'
        ADMIN = 'admin', 'Administrator'

    class Gender(models.TextChoices):
        MALE = 'Male', 'Male'
        FEMALE = 'Female', 'Female'
        OTHER = 'Other', 'Other'

    username = None
    first_name = None
    last_name = None

    email = models.EmailField('email address', unique=True)
    full_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=20)
    phone_normalized = models.CharField(max_length=20, unique=True, null=True, blank=True, editable=False)
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=10, choices=Gender.choices, blank=True)
    blood_group = models.CharField(max_length=3, choices=BloodGroup.choices, blank=True)
    state = models.CharField(max_length=80, blank=True)
    district = models.CharField(max_length=80, blank=True)
    city = models.CharField(max_length=80, blank=True)
    address = models.CharField(max_length=255, blank=True)
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.USER)
    avatar = models.ImageField(upload_to='avatars/', blank=True)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['full_name']

    objects = UserManager()

    class Meta:
        ordering = ['full_name']

    def __str__(self):
        return f'{self.full_name} <{self.email}>'

    def save(self, *args, **kwargs):
        self.email = (self.email or '').lower()
        self.phone_normalized = normalize_phone(self.phone) or None
        super().save(*args, **kwargs)

    # --- display helpers used by templates ---------------------------------
    @property
    def first_name_display(self):
        return (self.full_name or self.email).split()[0]

    @property
    def initial(self):
        return (self.full_name or self.email)[:1].upper()

    @property
    def location(self):
        return ', '.join(p for p in (self.city, self.state) if p)

    @property
    def is_platform_admin(self):
        return self.is_staff or self.role == self.Role.ADMIN

    @property
    def donor_profile_or_none(self):
        return getattr(self, 'donor_profile', None)

    @property
    def is_donor(self):
        return self.donor_profile_or_none is not None

    @property
    def role_title(self):
        if self.is_platform_admin:
            return 'Administrator'
        return 'Requester & Donor' if self.is_donor else 'Requester'

    @property
    def age(self):
        if not self.date_of_birth:
            return None
        today = date.today()
        dob = self.date_of_birth
        return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
