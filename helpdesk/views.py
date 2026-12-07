from datetime import timedelta

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F, Q
from django.http import FileResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from . import services
from .classifier import suggest_category
from .forms import RatingForm, ReplyForm, StaffUpdateForm, TicketCreateForm
from .models import Attachment, CannedResponse, Department, Ticket


def _get_ticket(request, number):
    ticket = get_object_or_404(Ticket.objects.select_related("category", "department", "author", "assignee"), number=number)
    if not Ticket.objects.visible_to(request.user).filter(pk=ticket.pk).exists():
        raise PermissionDenied
    return ticket


def _save_attachment(ticket, user, upload):
    if upload:
        Attachment.objects.create(ticket=ticket, uploaded_by=user, file=upload, original_name=upload.name[:255])


def ticket_list(request):
    user = request.user
    qs = Ticket.objects.visible_to(user).select_related("category", "department", "assignee", "author")
    status = request.GET.get("status", "")
    view = request.GET.get("view", "open" if user.is_service_staff else "all")
    q = request.GET.get("q", "").strip()
    if view == "open":
        qs = qs.open()
    elif view == "overdue":
        qs = qs.overdue()
    elif view == "mine" and user.is_service_staff:
        qs = qs.filter(assignee=user).open()
    elif view == "unassigned" and user.is_service_staff:
        qs = qs.filter(assignee__isnull=True).open()
    if status:
        qs = qs.filter(status=status)
    if q:
        qs = qs.filter(Q(number__icontains=q) | Q(subject__icontains=q) | Q(description__icontains=q) | Q(author__last_name__icontains=q))
    if user.is_service_staff:
        qs = qs.order_by("due_at")
    page = Paginator(qs, 20).get_page(request.GET.get("page"))
    return render(request, "helpdesk/list.html", {"page": page, "view": view, "status": status, "q": q, "statuses": Ticket.Status.choices})


def ticket_create(request):
    from .models import Category

    initial = {}
    if request.GET.get("category"):
        initial["category"] = Category.objects.filter(code=request.GET["category"], is_active=True).values_list("pk", flat=True).first()
    form = TicketCreateForm(request.POST or None, request.FILES or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        text = f"{data['subject']}\n{data['description']}"
        suggested, prediction = suggest_category(text)
        category = data["category"] or suggested
        if category is None:
            category = Category.objects.filter(code="general-question").first() or Category.objects.filter(is_active=True).first()
        ticket = services.create_ticket(
            author=request.user,
            category=category,
            subject=data["subject"],
            description=data["description"],
            priority=data["priority"],
            suggestion=prediction,
            suggested_category=suggested,
        )
        _save_attachment(ticket, request.user, data.get("attachment"))
        messages.success(
            request,
            _("Обращение %(number)s создано. Срок ответа — до %(due)s.")
            % {"number": ticket.number, "due": timezone.localtime(ticket.due_at).strftime("%d.%m.%Y %H:%M")},
        )
        return redirect(ticket)
    return render(request, "helpdesk/create.html", {"form": form, "departments": Department.objects.prefetch_related("categories")})


def ticket_detail(request, number):
    ticket = _get_ticket(request, number)
    user = request.user
    is_staff = user.is_service_staff
    thread = ticket.messages.select_related("author")
    if not is_staff:
        thread = thread.filter(is_internal=False)
    reply_form = ReplyForm()
    staff_form = None
    if is_staff:
        staff_form = StaffUpdateForm(
            ticket=ticket,
            initial={"status": ticket.status, "priority": ticket.priority, "category": ticket.category_id, "assignee": ticket.assignee_id},
        )
    context = {
        "ticket": ticket,
        "thread": thread,
        "reply_form": reply_form,
        "staff_form": staff_form,
        "rating_form": RatingForm()
        if ticket.author == user and ticket.status in {Ticket.Status.RESOLVED, Ticket.Status.CLOSED} and not ticket.rating
        else None,
        "events": ticket.events.select_related("actor") if is_staff else None,
        "attachments": ticket.attachments.all(),
        "canned": CannedResponse.objects.filter(department=ticket.department) if is_staff else None,
    }
    return render(request, "helpdesk/detail.html", context)


@require_POST
def ticket_reply(request, number):
    ticket = _get_ticket(request, number)
    if ticket.status == Ticket.Status.CLOSED:
        messages.error(request, _("Обращение закрыто. Создайте новое."))
        return redirect(ticket)
    form = ReplyForm(request.POST, request.FILES)
    if form.is_valid():
        services.add_message(ticket, request.user, form.cleaned_data["body"], internal=form.cleaned_data["is_internal"])
        _save_attachment(ticket, request.user, form.cleaned_data.get("attachment"))
        messages.success(request, _("Сообщение отправлено."))
    else:
        for errors in form.errors.values():
            messages.error(request, errors[0])
    return redirect(ticket)


@require_POST
def ticket_staff_update(request, number):
    ticket = _get_ticket(request, number)
    if not request.user.is_service_staff:
        raise PermissionDenied
    form = StaffUpdateForm(request.POST, ticket=ticket)
    if not form.is_valid():
        messages.error(request, _("Проверьте поля формы."))
        return redirect(ticket)
    data = form.cleaned_data
    try:
        rerouted_now = data["category"].pk != ticket.category_id
        if rerouted_now:
            services.reroute(ticket, request.user, data["category"])
        if data["priority"] != ticket.priority:
            services.log_event(ticket, request.user, "priority", ticket.priority, data["priority"])
            ticket.priority = data["priority"]
            ticket.due_at = ticket.compute_due_at(ticket.created_at)
            ticket.save()
        if data["assignee"] != ticket.assignee and not rerouted_now:
            services.assign(ticket, request.user, data["assignee"])
        services.change_status(ticket, request.user, data["status"])
    except services.TransitionError:
        messages.error(request, _("Такой переход статуса недопустим."))
        return redirect(ticket)
    messages.success(request, _("Изменения сохранены."))
    if (
        ticket.department_id != request.user.department_id
        and not request.user.role == request.user.Role.ADMIN
        and not request.user.is_superuser
    ):
        return redirect("helpdesk:list")
    return redirect(ticket)


@require_POST
def ticket_student_action(request, number):
    ticket = _get_ticket(request, number)
    if ticket.author != request.user:
        raise PermissionDenied
    action = request.POST.get("action")
    try:
        if action == "close" and ticket.status != Ticket.Status.CLOSED:
            services.change_status(ticket, request.user, Ticket.Status.CLOSED)
            messages.success(request, _("Обращение закрыто."))
        elif action == "reopen" and ticket.can_reopen:
            services.change_status(ticket, request.user, Ticket.Status.IN_PROGRESS)
            services.notify_staff(ticket, _("Обращение %(number)s переоткрыто студентом") % {"number": ticket.number})
            messages.success(request, _("Обращение переоткрыто."))
        elif action == "rate":
            form = RatingForm(request.POST)
            if form.is_valid() and not ticket.rating:
                ticket.rating = form.cleaned_data["rating"]
                ticket.rating_comment = form.cleaned_data["rating_comment"]
                ticket.save(update_fields=["rating", "rating_comment", "updated_at"])
                services.log_event(ticket, request.user, "rating", "", ticket.rating)
                messages.success(request, _("Спасибо за оценку!"))
    except services.TransitionError:
        messages.error(request, _("Такой переход статуса недопустим."))
    return redirect(ticket)


@require_POST
def classify_api(request):
    """Подсказка категории в форме создания обращения (не сохраняет данные).

    Только POST: текст обращения может содержать персональные данные, а GET-параметры
    оседают в access-логах сервера и прокси (минимизация ПДн, Закон РК № 94-V).
    """
    text = request.POST.get("text", "")[:2000]
    if len(text.strip()) < 8:
        return JsonResponse({"category": None})
    category, prediction = suggest_category(text)
    if not category:
        return JsonResponse({"category": None, "source": prediction.source})
    return JsonResponse(
        {
            "category": category.pk,
            "label": f"{category.department.localized_name()} — {category.localized_name()}",
            "confidence": prediction.confidence,
            "source": prediction.source,
            "sla_hours": category.sla_hours,
        }
    )


def services_catalog(request):
    departments = (
        Department.objects.prefetch_related("categories")
        .annotate(open_count=Count("tickets", filter=~Q(tickets__status__in=["resolved", "closed"])))
        .order_by("name")
    )
    return render(request, "helpdesk/catalog.html", {"departments": departments})


def stats(request):
    """Операционная аналитика: SLA, скорость, удовлетворённость, качество подсказок."""
    user = request.user
    if not user.is_service_staff:
        raise PermissionDenied
    days = int(request.GET.get("days", 30)) if request.GET.get("days", "30").isdigit() else 30
    since = timezone.now() - timedelta(days=days)
    base = Ticket.objects.visible_to(user).filter(created_at__gte=since)
    resolved = base.filter(resolved_at__isnull=False)
    total = base.count()
    resolved_count = resolved.count()
    within_sla = resolved.filter(resolved_at__lte=F("due_at")).count()
    responded = base.filter(first_response_at__isnull=False)
    avg_first = responded.aggregate(v=Avg(ExpressionWrapper(F("first_response_at") - F("created_at"), output_field=DurationField())))["v"]
    avg_resolve = resolved.aggregate(v=Avg(ExpressionWrapper(F("resolved_at") - F("created_at"), output_field=DurationField())))["v"]
    rated = base.filter(rating__isnull=False)
    suggested = base.filter(suggested_category__isnull=False)
    suggestion_hits = suggested.filter(suggested_category=F("category")).count()
    by_department = (
        base.values("department__name")
        .annotate(
            total=Count("id"),
            open=Count("id", filter=~Q(status__in=["resolved", "closed"])),
            overdue=Count("id", filter=Q(due_at__lt=timezone.now()) & ~Q(status__in=["resolved", "closed"])),
            avg_rating=Avg("rating"),
        )
        .order_by("-total")
    )
    by_category = base.values("category__name", "department__name").annotate(total=Count("id")).order_by("-total")[:10]
    context = {
        "days": days,
        "total": total,
        "open": base.open().count(),
        "overdue": base.overdue().count(),
        "resolved_count": resolved_count,
        "sla_pct": round(100 * within_sla / resolved_count) if resolved_count else None,
        "avg_first_h": round(avg_first.total_seconds() / 3600, 1) if avg_first else None,
        "avg_resolve_h": round(avg_resolve.total_seconds() / 3600, 1) if avg_resolve else None,
        "csat": round(rated.aggregate(v=Avg("rating"))["v"], 2) if rated.exists() else None,
        "rated_count": rated.count(),
        "suggestion_total": suggested.count(),
        "suggestion_acc": round(100 * suggestion_hits / suggested.count()) if suggested.exists() else None,
        "by_department": by_department,
        "by_category": by_category,
    }
    return render(request, "helpdesk/stats.html", context)


def attachment_download(request, number, pk):
    """Выдача вложения только тем, кто видит обращение."""
    ticket = _get_ticket(request, number)
    attachment = get_object_or_404(Attachment, pk=pk, ticket=ticket)
    return FileResponse(attachment.file.open("rb"), as_attachment=True, filename=attachment.original_name)
