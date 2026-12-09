from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone

from bloodconnect.choices import BloodGroup


class DonorProfile(models.Model):
    """PRD 6.2 — one per user who has registered as a donor."""

    class Availability(models.TextChoices):
        AVAILABLE = 'Available', 'Available'
        UNAVAILABLE = 'Unavailable', 'Unavailable'

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='donor_profile')
    availability_status = models.CharField(max_length=12, choices=Availability.choices, default=Availability.AVAILABLE)
    last_donation_date = models.DateField(null=True, blank=True)
    total_donations = models.PositiveIntegerField(default=0)
    # Optional coordinates for the donor map; the map falls back to a stable layout without them.
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['user__full_name']

    def __str__(self):
        return f'{self.user.full_name} ({self.blood_group})'

    def get_absolute_url(self):
        return reverse('donors:profile', args=[self.pk])

    @property
    def blood_group(self):
        return self.user.blood_group

    @property
    def is_available(self):
        return self.availability_status == self.Availability.AVAILABLE


class DonationHistory(models.Model):
    """PRD 6.8 — a completed (or recorded) donation by a donor."""

    class Status(models.TextChoices):
        COMPLETED = 'Completed', 'Completed'
        SCHEDULED = 'Scheduled', 'Scheduled'
        CANCELLED = 'Cancelled', 'Cancelled'

    donor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='donations')
    request = models.ForeignKey('blood_requests.BloodRequest', on_delete=models.SET_NULL, null=True, blank=True,
                                related_name='donations')
    hospital_name = models.CharField(max_length=150)
    donation_date = models.DateField(default=timezone.localdate)
    units = models.PositiveSmallIntegerField(default=1)
    blood_group = models.CharField(max_length=3, choices=BloodGroup.choices)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.COMPLETED)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-donation_date', '-pk']
        verbose_name_plural = 'donation history'

    def __str__(self):
        return f'{self.donor.full_name} @ {self.hospital_name} on {self.donation_date}'


class DonationInterest(models.Model):
    """PRD Module 13 — a donor's public "I can donate from <date>" post."""

    class ContactPreference(models.TextChoices):
        IN_APP = 'In-App Messaging', 'In-App Messaging'
        PHONE = 'Phone Call & WhatsApp', 'Phone Call & WhatsApp'
        ANY = 'Any channel', 'Any Channel'

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='donation_interests')
    blood_group = models.CharField(max_length=3, choices=BloodGroup.choices)
    preferred_location = models.CharField(max_length=150)
    city = models.CharField(max_length=80, blank=True)
    availability_date = models.DateField()
    contact_preference = models.CharField(max_length=30, choices=ContactPreference.choices,
                                          default=ContactPreference.IN_APP)
    additional_info = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user.full_name} – {self.blood_group} from {self.availability_date}'

    @property
    def is_expired(self):
        return self.availability_date < timezone.localdate()
