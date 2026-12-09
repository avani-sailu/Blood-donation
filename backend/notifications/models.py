from django.conf import settings
from django.db import models


class Notification(models.Model):
    """PRD 6.5 / Module 14 — an in-site notification."""

    class Type(models.TextChoices):
        NEW_REQUEST = 'new_request', 'New blood request'
        MATCHING_REQUEST = 'matching_request', 'Matching blood requirement'
        DONOR_ACCEPTED = 'donor_accepted', 'Donor accepted request'
        REQUESTER_SELECTED = 'requester_selected', 'Requester selected donor'
        STATUS_CHANGED = 'status_changed', 'Request status changed'
        NEW_MESSAGE = 'new_message', 'New message'
        REQUEST_COMPLETED = 'request_completed', 'Request completed'
        GENERAL = 'general', 'General'

    ICONS = {
        'donor_accepted': '🩸', 'new_message': '💬', 'requester_selected': '🎉',
        'matching_request': '🚨', 'request_completed': '✅', 'status_changed': '🔄',
    }

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications')
    request = models.ForeignKey('blood_requests.BloodRequest', on_delete=models.CASCADE, null=True, blank=True,
                                related_name='notifications')
    type = models.CharField(max_length=20, choices=Type.choices, default=Type.GENERAL)
    title = models.CharField(max_length=150)
    message = models.TextField()
    link = models.CharField(max_length=255, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-pk']

    def __str__(self):
        return f'{self.user.email}: {self.title}'

    @property
    def icon(self):
        return self.ICONS.get(self.type, '🔔')
