"""Messaging rules (PRD Module 15).

* A conversation about a request is allowed between its requester and a donor who has
  accepted it ("messaging is available after a donor responds to a request").
* A conversation without a request ("Contact Donor" on Find Donors / donation posts) is
  allowed with any registered donor — registering as a donor is their consent to be contacted.
"""
from django.db import transaction
from django.utils import timezone

from blood_requests.models import Acceptance
from notifications.models import Notification
from notifications.services import notify

from .models import Conversation, Message


class MessagingError(Exception):
    pass


@transaction.atomic
def start_conversation(user, other, request=None):
    if other.pk == user.pk:
        raise MessagingError('You cannot message yourself.')
    if request is not None:
        if request.requester_id == user.pk:
            requester, donor = user, other
        elif request.requester_id == other.pk:
            requester, donor = other, user
        else:
            raise MessagingError('Only the requester and donors who accepted this request can chat about it.')
        responded = request.acceptances.filter(donor=donor).exclude(status=Acceptance.Status.WITHDRAWN).exists()
        if not responded:
            raise MessagingError('Messaging opens once the donor has accepted this request.')
    else:
        if hasattr(other, 'donor_profile'):
            requester, donor = user, other
        elif hasattr(user, 'donor_profile'):
            requester, donor = other, user
        else:
            raise MessagingError('You can only start a direct conversation with a registered donor.')
        # Reuse any existing thread between the two people.
        existing = (Conversation.for_user(user).filter(requester__in=(user, other), donor__in=(user, other))
                    .order_by('-updated_at').first())
        if existing:
            return existing
    conv, _ = Conversation.objects.get_or_create(request=request, requester=requester, donor=donor)
    return conv


@transaction.atomic
def send_message(conversation, sender, content):
    content = (content or '').strip()
    if not content:
        raise MessagingError('Please type a message first.')
    if not conversation.has_participant(sender):
        raise MessagingError('You are not part of this conversation.')
    msg = Message.objects.create(conversation=conversation, sender=sender, content=content[:2000])
    Conversation.objects.filter(pk=conversation.pk).update(updated_at=timezone.now())

    # One unread "new message" notification per conversation is enough.
    recipient = conversation.other_party(sender)
    link = conversation.get_absolute_url()
    if not Notification.objects.filter(user=recipient, type=Notification.Type.NEW_MESSAGE,
                                       link=link, is_read=False).exists():
        notify(recipient, Notification.Type.NEW_MESSAGE, f'New Message from {sender.full_name}',
               f'{sender.first_name_display} sent you a message'
               + (f' regarding request {conversation.request.code}.' if conversation.request else '.'),
               request=conversation.request, link=link)
    return msg


def mark_read(conversation, reader):
    return conversation.messages.filter(is_read=False).exclude(sender=reader).update(is_read=True)


def unread_count(user):
    return (Message.objects.filter(is_read=False, conversation__in=Conversation.for_user(user))
            .exclude(sender=user).count())
