from django.conf import settings
from django.db import models


class Report(models.Model):
    """A user's report about a blood request (PRD 2.3 "Manage reported content")."""

    class Status(models.TextChoices):
        OPEN = 'Open', 'Open'
        RESOLVED = 'Resolved', 'Resolved'

    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='reports')
    request = models.ForeignKey('blood_requests.BloodRequest', on_delete=models.CASCADE, related_name='reports')
    reason = models.TextField(max_length=1000)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['status', '-created_at']

    def __str__(self):
        return f'Report on {self.request.code} by {self.reporter.full_name}'
