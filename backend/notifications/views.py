from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from bloodconnect.utils import wants_json

from .models import Notification
from .services import unread_count


def _own(request, pk):
    return get_object_or_404(Notification, pk=pk, user=request.user)


@login_required
def notification_list(request):
    """Module 14."""
    return render(request, 'notifications/notifications.html', {
        'notifications': Notification.objects.filter(user=request.user),
    })


@login_required
@require_POST
def open_notification(request, pk):
    """Mark read, then follow the notification's link."""
    n = _own(request, pk)
    if not n.is_read:
        n.is_read = True
        n.save(update_fields=['is_read'])
    if n.link and url_has_allowed_host_and_scheme(n.link, {request.get_host()}, request.is_secure()):
        return redirect(n.link)
    return redirect('notifications:list')


@login_required
@require_POST
def mark_read(request, pk):
    n = _own(request, pk)
    n.is_read = True
    n.save(update_fields=['is_read'])
    if wants_json(request):
        return JsonResponse({'ok': True, 'unread': unread_count(request.user)})
    return redirect('notifications:list')


@login_required
@require_POST
def mark_all_read(request):
    Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    if wants_json(request):
        return JsonResponse({'ok': True, 'unread': 0})
    messages.info(request, 'All notifications marked as read.')
    return redirect('notifications:list')


@login_required
@require_POST
def delete_notification(request, pk):
    _own(request, pk).delete()
    if wants_json(request):
        return JsonResponse({'ok': True, 'unread': unread_count(request.user)})
    messages.info(request, 'Notification deleted.')
    return redirect('notifications:list')
