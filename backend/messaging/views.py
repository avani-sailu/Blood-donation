from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import dateformat, timezone
from django.views.decorators.http import require_POST

from blood_requests.models import BloodRequest
from bloodconnect.utils import wants_json

from . import services
from .models import Conversation, Message


def _own_conversation(request, pk):
    return get_object_or_404(Conversation.for_user(request.user).select_related('requester', 'donor', 'request'),
                             pk=pk)


def message_json(msg, viewer):
    return {
        'id': msg.pk,
        'content': msg.content,
        'mine': msg.sender_id == viewer.pk,
        'time': dateformat.format(timezone.localtime(msg.sent_at), 'd M, H:i'),
    }


@login_required
def inbox(request):
    """Module 15: conversation list + the active thread (?c=<id>)."""
    user = request.user
    conversations = list(
        Conversation.for_user(user).select_related('requester', 'donor', 'request')
        .annotate(unread=Count('messages', filter=Q(messages__is_read=False) & ~Q(messages__sender=user)))
    )
    for conv in conversations:
        conv.partner = conv.other_party(user)
        conv.last = conv.messages.order_by('-sent_at', '-pk').first()

    active = None
    if request.GET.get('c', '').isdigit():
        active = _own_conversation(request, request.GET['c'])
    elif conversations:
        active = conversations[0]
    thread = []
    if active:
        services.mark_read(active, user)
        for conv in conversations:
            if conv.pk == active.pk:
                conv.unread = 0
        active.partner = active.other_party(user)
        thread = active.messages.select_related('sender')
    return render(request, 'messaging/messages.html', {
        'conversations': conversations,
        'active': active,
        'thread': thread,
    })


@login_required
@require_POST
def start(request):
    """Open (or reuse) a conversation with another user, optionally about a request."""
    user_id, request_id = request.POST.get('user_id', ''), request.POST.get('request_id', '')
    other = get_object_or_404(get_user_model(), pk=int(user_id) if user_id.isdigit() else 0, is_active=True)
    req = None
    if request_id.isdigit():
        req = get_object_or_404(BloodRequest, pk=request.POST['request_id'])
    try:
        conv = services.start_conversation(request.user, other, request=req)
    except services.MessagingError as exc:
        messages.error(request, str(exc))
        return redirect(request.POST.get('next') if str(request.POST.get('next', '')).startswith('/')
                        else 'messaging:inbox')
    return redirect(conv)


@login_required
@require_POST
def send(request, pk):
    conv = _own_conversation(request, pk)
    try:
        msg = services.send_message(conv, request.user, request.POST.get('content', ''))
    except services.MessagingError as exc:
        if wants_json(request):
            return JsonResponse({'error': str(exc)}, status=400)
        messages.warning(request, str(exc))
        return redirect(conv)
    if wants_json(request):
        return JsonResponse({'message': message_json(msg, request.user)})
    return redirect(conv)


@login_required
def poll(request, pk):
    """New messages after ?after=<id>, for the open chat window."""
    conv = _own_conversation(request, pk)
    try:
        after = int(request.GET.get('after', 0))
    except ValueError:
        after = 0
    new = list(conv.messages.filter(pk__gt=after))
    Message.objects.filter(pk__in=[m.pk for m in new], is_read=False).exclude(sender=request.user) \
        .update(is_read=True)
    return JsonResponse({'messages': [message_json(m, request.user) for m in new]})
