from django.contrib import messages
from django.contrib.auth.decorators import login_not_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import connection
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from community.models import Topic
from helpdesk.models import Ticket
from knowledge.models import Article
from knowledge.views import search_articles

from .forms import AnnouncementForm
from .models import Announcement, Notification


def home(request):
    user = request.user
    tickets = Ticket.objects.visible_to(user).select_related("department", "category")
    ctx = {
        "announcements": Announcement.for_user(user).select_related("department")[:5],
        "notifications": user.notifications.filter(is_read=False)[:6],
        "popular_articles": Article.objects.filter(is_published=True).order_by("-views")[:5],
        "latest_topics": Topic.objects.filter(is_hidden=False).select_related("section")[:5],
    }
    if user.is_service_staff:
        ctx.update(
            queue_open=tickets.open().count(),
            queue_overdue=tickets.overdue().count(),
            queue_unassigned=tickets.open().filter(assignee__isnull=True).count(),
            queue_mine=tickets.open().filter(assignee=user).count(),
            urgent=tickets.open().order_by("due_at")[:6],
        )
    else:
        ctx.update(
            my_open=tickets.open()[:5],
            my_open_count=tickets.open().count(),
            my_resolved_count=tickets.filter(status__in=["resolved", "closed"]).count(),
        )
    return render(request, "core/home.html", ctx)


def announcements(request):
    page = Paginator(Announcement.for_user(request.user).select_related("department"), 10).get_page(request.GET.get("page"))
    return render(request, "core/announcements.html", {"page": page})


def announcement_create(request):
    if not request.user.is_service_staff:
        raise PermissionDenied
    form = AnnouncementForm(request.POST or None, initial={"department": request.user.department_id})
    if request.method == "POST" and form.is_valid():
        ann = form.save(commit=False)
        ann.author = request.user
        ann.save()
        messages.success(request, _("Объявление опубликовано."))
        return redirect("core:announcements")
    return render(request, "core/announcement_form.html", {"form": form})


def notifications(request):
    items = request.user.notifications.all()[:100]
    return render(request, "core/notifications.html", {"items": items})


def _safe_next(request, url, fallback):
    """Редирект только на свой сайт: отсекает //evil.com, /\\evil.com, https://evil.com (open redirect)."""
    if url and url_has_allowed_host_and_scheme(url, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return url
    return fallback


@require_POST
def notifications_read(request):
    request.user.notifications.filter(is_read=False).update(is_read=True)
    return redirect(_safe_next(request, request.POST.get("next"), "core:notifications"))


def notification_open(request, pk):
    note = get_object_or_404(Notification, pk=pk, user=request.user)
    note.is_read = True
    note.save(update_fields=["is_read"])
    return redirect(_safe_next(request, note.url, "/"))


def search(request):
    q = request.GET.get("q", "").strip()[:100]
    results = {}
    if len(q) >= 2:
        results["articles"] = search_articles(q, 10)
        results["topics"] = Topic.objects.filter(is_hidden=False).filter(Q(title__icontains=q) | Q(body__icontains=q))[:10]
        results["tickets"] = Ticket.objects.visible_to(request.user).filter(Q(number__icontains=q) | Q(subject__icontains=q))[:10]
    return render(request, "core/search.html", {"q": q, "results": results})


@login_not_required
@never_cache
def healthz(request):
    """Проверка живости для Uptime Kuma / Docker healthcheck (SLO-1)."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        return JsonResponse({"status": "ok"})
    except Exception:  # noqa: BLE001
        return JsonResponse({"status": "db_unavailable"}, status=503)
