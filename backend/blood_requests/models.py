from django.conf import settings
from django.db import models
from django.db.models import Count, Q
from django.urls import reverse

from bloodconnect.choices import BloodGroup

STATUS_CSS = {
    'Open': 'status-open',
    'Donor Interested': 'status-interested',
    'Donor Selected': 'status-selected',
    'In Progress': 'status-inprogress',
    'Completed': 'status-completed',
    'Cancelled': 'status-cancelled',
}
URGENCY_CSS = {'Critical': 'urgency-critical', 'Urgent': 'urgency-urgent', 'Normal': 'urgency-normal'}


class BloodRequest(models.Model):
    """PRD 6.3 / Module 6 — a requirement for blood published by a requester."""

    class Urgency(models.TextChoices):
        CRITICAL = 'Critical', 'Critical'
        URGENT = 'Urgent', 'Urgent'
        NORMAL = 'Normal', 'Normal'

    class Status(models.TextChoices):
        OPEN = 'Open', 'Open'
        DONOR_INTERESTED = 'Donor Interested', 'Donor Interested'
        DONOR_SELECTED = 'Donor Selected', 'Donor Selected'
        IN_PROGRESS = 'In Progress', 'In Progress'
        COMPLETED = 'Completed', 'Completed'
        CANCELLED = 'Cancelled', 'Cancelled'

    # Statuses in which donors may still accept (PRD Module 8: "only active requests").
    ACCEPTING = (Status.OPEN, Status.DONOR_INTERESTED)
    # Statuses the requester may still edit (PRD 2.1: "edit eligible requests").
    EDITABLE = (Status.OPEN, Status.DONOR_INTERESTED)
    CLOSED = (Status.COMPLETED, Status.CANCELLED)

    requester = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='blood_requests')
    patient_name = models.CharField(max_length=120)
    blood_group = models.CharField(max_length=3, choices=BloodGroup.choices)
    units = models.PositiveSmallIntegerField(default=1)
    hospital_name = models.CharField(max_length=150)
    hospital_address = models.CharField(max_length=255, blank=True)
    district = models.CharField(max_length=80, blank=True)
    city = models.CharField(max_length=80)
    required_date = models.DateField()
    contact_number = models.CharField(max_length=20)
    urgency = models.CharField(max_length=10, choices=Urgency.choices, default=Urgency.CRITICAL)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN)
    selected_donor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                       related_name='selected_for_requests')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at', '-pk']

    def __str__(self):
        return f'{self.code} – {self.patient_name} ({self.blood_group})'

    def get_absolute_url(self):
        return reverse('blood_requests:detail', args=[self.pk])

    @property
    def code(self):
        """Human-facing request ID, e.g. REQ-101 (PRD: "Generate unique request ID")."""
        return f'REQ-{100 + self.pk}' if self.pk else 'REQ-NEW'

    @property
    def location(self):
        return ', '.join(p for p in (self.city, self.district) if p)

    @property
    def status_css(self):
        return STATUS_CSS.get(self.status, 'status-open')

    @property
    def urgency_css(self):
        return URGENCY_CSS.get(self.urgency, 'urgency-normal')

    @property
    def is_accepting(self):
        return self.status in self.ACCEPTING

    @property
    def is_editable(self):
        return self.status in self.EDITABLE

    @property
    def is_closed(self):
        return self.status in self.CLOSED

    @property
    def active_acceptances(self):
        return self.acceptances.exclude(status=Acceptance.Status.WITHDRAWN)

    @classmethod
    def with_interest_count(cls, qs=None):
        qs = qs if qs is not None else cls.objects.all()
        return qs.annotate(interest_count=Count(
            'acceptances', filter=~Q(acceptances__status=Acceptance.Status.WITHDRAWN)))

    @classmethod
    def stats_for(cls, user):
        mine = cls.objects.filter(requester=user)
        return {
            'total': mine.count(),
            'active': mine.exclude(status__in=cls.CLOSED).count(),
            'interested_donors': Acceptance.objects.filter(request__requester=user)
                                                   .exclude(status=Acceptance.Status.WITHDRAWN).count(),
            'completed': mine.filter(status=cls.Status.COMPLETED).count(),
        }


class Acceptance(models.Model):
    """PRD 6.4 — a donor's "I can donate" response to a request."""

    class Status(models.TextChoices):
        INTERESTED = 'Interested', 'Interested'
        SELECTED = 'Selected', 'Selected'
        NOT_SELECTED = 'Not Selected', 'Not Selected'
        COMPLETED = 'Completed', 'Completed'
        WITHDRAWN = 'Withdrawn', 'Withdrawn'

    WITHDRAWABLE = (Status.INTERESTED, Status.SELECTED)

    request = models.ForeignKey(BloodRequest, on_delete=models.CASCADE, related_name='acceptances')
    donor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='acceptances')
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.INTERESTED)
    note = models.TextField(blank=True)
    accepted_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['accepted_at']
        constraints = [models.UniqueConstraint(fields=['request', 'donor'], name='unique_acceptance_per_donor')]

    def __str__(self):
        return f'{self.donor.full_name} → {self.request.code} ({self.status})'

    @property
    def status_css(self):
        return {
            'Selected': 'status-selected', 'Completed': 'status-completed',
            'Withdrawn': 'status-cancelled', 'Not Selected': 'status-cancelled',
        }.get(self.status, 'status-interested')

    @property
    def can_withdraw(self):
        return self.status in self.WITHDRAWABLE and not self.request.is_closed
