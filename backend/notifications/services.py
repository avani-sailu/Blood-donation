from .models import Notification


def notify(user, type, title, message, request=None, link=''):
    """Create an in-site notification. `link` defaults to the request's detail page."""
    if not link and request is not None:
        link = request.get_absolute_url()
    return Notification.objects.create(user=user, type=type, title=title, message=message,
                                       request=request, link=link)


def unread_count(user):
    return Notification.objects.filter(user=user, is_read=False).count()
