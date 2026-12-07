"""Бизнес-операции над обращениями: изменение статуса, ответы, уведомления, аудит."""

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from core.models import Notification

from .models import Ticket, TicketEvent, TicketMessage


def log_event(ticket, actor, kind, old="", new=""):
    TicketEvent.objects.create(ticket=ticket, actor=actor, kind=kind, old_value=str(old)[:120], new_value=str(new)[:120])


def notify_staff(ticket, text):
    members = ticket.department.members.filter(is_active=True)
    if ticket.assignee_id:
        members = members.filter(pk=ticket.assignee_id)
    for user in members:
        Notification.send(user, text, ticket.get_absolute_url())


@transaction.atomic
def create_ticket(*, author, category, subject, description, priority=Ticket.Priority.NORMAL, suggestion=None, suggested_category=None):
    ticket = Ticket(author=author, category=category, subject=subject, description=description, priority=priority)
    if suggestion is not None:
        ticket.suggested_category = suggested_category
        ticket.suggestion_source = suggestion.source
        ticket.suggestion_confidence = suggestion.confidence
    ticket.save()
    log_event(ticket, author, "created", "", ticket.category.code)
    notify_staff(ticket, _("Новое обращение %(number)s: %(subject)s") % {"number": ticket.number, "subject": subject[:80]})
    return ticket


@transaction.atomic
def add_message(ticket, author, body, *, internal=False):
    message = TicketMessage.objects.create(ticket=ticket, author=author, body=body, is_internal=internal and author.is_service_staff)
    if author.is_service_staff and not message.is_internal:
        if ticket.first_response_at is None:
            ticket.first_response_at = timezone.now()
        if ticket.status == Ticket.Status.NEW:
            change_status(ticket, author, Ticket.Status.IN_PROGRESS, save=False)
        ticket.save()
        Notification.send(ticket.author, _("Ответ по обращению %(number)s") % {"number": ticket.number}, ticket.get_absolute_url())
    elif not author.is_service_staff:
        if ticket.status == Ticket.Status.WAITING:
            change_status(ticket, author, Ticket.Status.IN_PROGRESS, save=False)
            ticket.save()
        notify_staff(ticket, _("Студент ответил по обращению %(number)s") % {"number": ticket.number})
    return message


ALLOWED_TRANSITIONS = {
    Ticket.Status.NEW: {Ticket.Status.IN_PROGRESS, Ticket.Status.WAITING, Ticket.Status.RESOLVED, Ticket.Status.CLOSED},
    Ticket.Status.IN_PROGRESS: {Ticket.Status.WAITING, Ticket.Status.RESOLVED, Ticket.Status.CLOSED},
    Ticket.Status.WAITING: {Ticket.Status.IN_PROGRESS, Ticket.Status.RESOLVED, Ticket.Status.CLOSED},
    Ticket.Status.RESOLVED: {Ticket.Status.CLOSED, Ticket.Status.IN_PROGRESS},
    Ticket.Status.CLOSED: set(),
}


class TransitionError(Exception):
    pass


def change_status(ticket, actor, new_status, *, save=True):
    old = ticket.status
    if new_status == old:
        return ticket
    if new_status not in ALLOWED_TRANSITIONS[old]:
        raise TransitionError(f"{old} → {new_status}")
    now = timezone.now()
    ticket.status = new_status
    if new_status == Ticket.Status.RESOLVED:
        ticket.resolved_at = now
    elif new_status == Ticket.Status.CLOSED:
        ticket.closed_at = now
        ticket.resolved_at = ticket.resolved_at or now
    elif new_status == Ticket.Status.IN_PROGRESS and old == Ticket.Status.RESOLVED:
        ticket.resolved_at = None  # переоткрыто
    if save:
        ticket.save()
    log_event(ticket, actor, "status", old, new_status)
    if actor != ticket.author:
        Notification.send(
            ticket.author,
            _("Статус обращения %(number)s: %(status)s") % {"number": ticket.number, "status": ticket.get_status_display()},
            ticket.get_absolute_url(),
        )
    return ticket


@transaction.atomic
def reroute(ticket, actor, category):
    """Перенаправить в другую категорию/подразделение (человек в контуре для ИИ)."""
    if category.pk == ticket.category_id:
        return ticket
    old = ticket.category.code
    ticket.category = category
    ticket.department = category.department
    ticket.assignee = None
    ticket.rerouted = True
    ticket.save()
    log_event(ticket, actor, "reroute", old, category.code)
    notify_staff(ticket, _("Обращение %(number)s перенаправлено в ваше подразделение") % {"number": ticket.number})
    return ticket


def assign(ticket, actor, assignee):
    old = ticket.assignee.username if ticket.assignee else ""
    ticket.assignee = assignee
    ticket.save()
    log_event(ticket, actor, "assign", old, assignee.username if assignee else "")
    if assignee and assignee != actor:
        Notification.send(assignee, _("Вам назначено обращение %(number)s") % {"number": ticket.number}, ticket.get_absolute_url())
