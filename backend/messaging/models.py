from django.conf import settings
from django.db import models
from django.db.models import Q
from django.urls import reverse


class Conversation(models.Model):
    """PRD 6.6 — a thread between a requester and a donor, optionally about one request."""

    request = models.ForeignKey('blood_requests.BloodRequest', on_delete=models.CASCADE, null=True, blank=True,
                                related_name='conversations')
    requester = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                  related_name='conversations_as_requester')
    donor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                              related_name='conversations_as_donor')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']
        constraints = [models.UniqueConstraint(fields=['request', 'requester', 'donor'], name='unique_conversation')]

    def __str__(self):
        return f'{self.requester.full_name} ↔ {self.donor.full_name}'

    def get_absolute_url(self):
        return reverse('messaging:inbox') + f'?c={self.pk}'

    @classmethod
    def for_user(cls, user):
        return cls.objects.filter(Q(requester=user) | Q(donor=user))

    def has_participant(self, user):
        return user.pk in (self.requester_id, self.donor_id)

    def other_party(self, user):
        return self.donor if user.pk == self.requester_id else self.requester


class Message(models.Model):
    """PRD 6.7."""

    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='sent_messages')
    content = models.TextField(max_length=2000)
    sent_at = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ['sent_at', 'pk']

    def __str__(self):
        return f'{self.sender.full_name}: {self.content[:40]}'
