def navigation(request):
    """Badge counts for the navbar bell and the sidebar (Notifications, Messages)."""
    user = getattr(request, 'user', None)
    if not user or not user.is_authenticated:
        return {}
    from messaging.services import unread_count as unread_messages
    from notifications.services import unread_count as unread_notifications
    return {
        'unread_notifications_count': unread_notifications(user),
        'unread_messages_count': unread_messages(user),
    }
