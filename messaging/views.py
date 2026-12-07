from django.contrib import messages as flash
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from accounts.models import User
from core.models import Notification

from .models import Conversation, Message


def inbox(request):
    conversations = (
        request.user.conversations.prefetch_related("participants")
        .annotate(unread=Count("messages", filter=Q(messages__read_at__isnull=True) & ~Q(messages__sender=request.user)))
        .order_by("-updated_at")
    )
    items = [{"conv": c, "other": c.other(request.user), "last": c.messages.last(), "unread": c.unread} for c in conversations]
    return render(request, "messaging/inbox.html", {"items": items})


def conversation(request, pk):
    conv = get_object_or_404(Conversation, pk=pk)
    if not conv.participants.filter(pk=request.user.pk).exists():
        raise PermissionDenied
    other = conv.other(request.user)
    if request.method == "POST":
        body = request.POST.get("body", "").strip()[:3000]
        if body:
            Message.objects.create(conversation=conv, sender=request.user, body=body)
            conv.updated_at = timezone.now()
            conv.save(update_fields=["updated_at"])
            if other:
                Notification.send(other, _("Новое сообщение от %(name)s") % {"name": request.user.display_name}, conv.get_absolute_url())
        return redirect(f"{conv.get_absolute_url()}#bottom")
    conv.messages.filter(read_at__isnull=True).exclude(sender=request.user).update(read_at=timezone.now())
    return render(request, "messaging/conversation.html", {"conv": conv, "other": other, "thread": conv.messages.select_related("sender")})


@require_POST
def start(request, username):
    other = get_object_or_404(User, username=username, is_active=True)
    if other == request.user:
        flash.error(request, _("Нельзя написать самому себе."))
        return redirect("messaging:inbox")
    return redirect(Conversation.between(request.user, other))
