def navigation(request):
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return {}
    from messaging.models import Message

    from .models import Notification

    unread_messages = Message.objects.filter(conversation__participants=user, read_at__isnull=True).exclude(sender=user).count()
    return {
        "unread_notifications": Notification.objects.filter(user=user, is_read=False).count(),
        "unread_messages": unread_messages,
    }
