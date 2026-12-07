from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone

from core.models import Notification
from helpdesk import services
from helpdesk.models import Attachment, Category, Ticket


@pytest.fixture
def ticket(student):
    cat = Category.objects.get(code="study-certificate")
    return services.create_ticket(author=student, category=cat, subject="Справка", description="Нужна справка в ЕНПФ")


def test_number_and_sla_due(ticket):
    assert ticket.number.startswith(f"CH-{timezone.localdate().year}-")
    assert ticket.department.code == "dean"
    expected = ticket.created_at + timedelta(hours=ticket.category.sla_hours)
    assert abs((ticket.due_at - expected).total_seconds()) < 2


def test_high_priority_halves_sla(student):
    cat = Category.objects.get(code="wifi")
    t = services.create_ticket(author=student, category=cat, subject="Wi-Fi", description="нет сети", priority="high")
    assert abs((t.due_at - t.created_at).total_seconds() - cat.sla_hours * 0.5 * 3600) < 2


def test_create_view_auto_classifies(login, student):
    client = login(student)
    resp = client.post(
        reverse("helpdesk:create"),
        {"subject": "Не пришла стипендия", "description": "Стипендия за декабрь не поступила", "priority": "normal"},
    )
    assert resp.status_code == 302
    t = Ticket.objects.filter(author=student).latest("created_at")
    assert t.category.code == "scholarship"
    assert t.suggestion_source == "baseline"
    assert Notification.objects.filter(user__department=t.department).exists()


def test_student_cannot_set_urgent(login, student):
    client = login(student)
    client.post(reverse("helpdesk:create"), {"subject": "Wi-Fi", "description": "нет интернета в корпусе", "priority": "urgent"})
    assert Ticket.objects.filter(author=student).latest("created_at").priority == "high"


def test_student_cannot_open_foreign_ticket(login, ticket, other_student):
    client = login(other_student)
    assert client.get(ticket.get_absolute_url()).status_code == 403


def test_staff_sees_only_own_department(login, ticket, it_staff, dean):
    assert login(it_staff).get(ticket.get_absolute_url()).status_code == 403
    assert login(dean).get(ticket.get_absolute_url()).status_code == 200


def test_staff_reply_sets_first_response_and_status(ticket, dean):
    services.add_message(ticket, dean, "Справка готова")
    ticket.refresh_from_db()
    assert ticket.first_response_at is not None
    assert ticket.status == Ticket.Status.IN_PROGRESS
    assert Notification.objects.filter(user=ticket.author).exists()


def test_internal_note_hidden_from_student(login, ticket, dean, student):
    services.add_message(ticket, dean, "секретная заметка", internal=True)
    html = login(student).get(ticket.get_absolute_url()).content.decode()
    assert "секретная заметка" not in html


def test_invalid_transition_rejected(ticket, dean):
    services.change_status(ticket, dean, Ticket.Status.CLOSED)
    with pytest.raises(services.TransitionError):
        services.change_status(ticket, dean, Ticket.Status.IN_PROGRESS)


def test_reroute_moves_department_and_logs(ticket, dean):
    wifi = Category.objects.get(code="wifi")
    services.reroute(ticket, dean, wifi)
    ticket.refresh_from_db()
    assert ticket.department.code == "it"
    assert ticket.rerouted
    assert ticket.events.filter(kind="reroute").exists()


def test_student_reopen_and_rate(login, ticket, dean, student):
    services.change_status(ticket, dean, Ticket.Status.RESOLVED)
    client = login(student)
    client.post(reverse("helpdesk:student_action", args=[ticket.number]), {"action": "reopen"})
    ticket.refresh_from_db()
    assert ticket.status == Ticket.Status.IN_PROGRESS and ticket.resolved_at is None
    services.change_status(ticket, dean, Ticket.Status.RESOLVED)
    client.post(reverse("helpdesk:student_action", args=[ticket.number]), {"action": "rate", "rating": 5})
    ticket.refresh_from_db()
    assert ticket.rating == 5


def test_staff_update_view_cannot_be_used_by_student(login, ticket, student):
    resp = login(student).post(reverse("helpdesk:staff_update", args=[ticket.number]), {"status": "closed"})
    assert resp.status_code == 403


def test_attachment_type_validation_and_access(login, ticket, student, other_student, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    client = login(student)
    bad = SimpleUploadedFile("virus.exe", b"MZ", content_type="application/octet-stream")
    client.post(reverse("helpdesk:reply", args=[ticket.number]), {"body": "файл", "attachment": bad})
    assert not Attachment.objects.exists()
    good = SimpleUploadedFile("doc.pdf", b"%PDF-1.4 test", content_type="application/pdf")
    client.post(reverse("helpdesk:reply", args=[ticket.number]), {"body": "файл", "attachment": good})
    att = Attachment.objects.get()
    url = reverse("helpdesk:attachment", args=[ticket.number, att.pk])
    assert client.get(url).status_code == 200
    assert login(other_student).get(url).status_code == 403


def test_stats_only_for_staff(login, student, dean):
    assert login(student).get(reverse("helpdesk:stats")).status_code == 403
    assert login(dean).get(reverse("helpdesk:stats")).status_code == 200


def test_classify_api(login, student):
    client = login(student)
    assert client.get(reverse("helpdesk:classify_api"), {"text": "забыл пароль"}).status_code == 405  # текст не в URL
    resp = client.post(reverse("helpdesk:classify_api"), {"text": "Не могу войти, забыл пароль от портала"})
    assert resp.json()["category"] == Category.objects.get(code="account-access").pk
