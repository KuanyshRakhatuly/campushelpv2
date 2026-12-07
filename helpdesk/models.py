"""Модуль обращений: «единое окно» поддержки студентов.

Жизненный цикл обращения:
NEW → IN_PROGRESS ⇄ WAITING (ждём ответ студента) → RESOLVED → CLOSED
Студент может переоткрыть RESOLVED в течение 7 дней (→ IN_PROGRESS).
"""

from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class Department(models.Model):
    code = models.SlugField(_("Код"), max_length=32, unique=True)
    name = models.CharField(_("Название"), max_length=120)
    name_kk = models.CharField(_("Название (қаз.)"), max_length=120, blank=True)
    name_en = models.CharField(_("Название (eng)"), max_length=120, blank=True)
    description = models.CharField(_("Описание"), max_length=255, blank=True)
    location = models.CharField(_("Кабинет / корпус"), max_length=120, blank=True)
    working_hours = models.CharField(_("Часы работы"), max_length=120, blank=True)
    email = models.EmailField(_("E-mail"), blank=True)
    phone = models.CharField(_("Телефон"), max_length=40, blank=True)
    icon = models.CharField(_("Иконка (эмодзи)"), max_length=8, blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name = _("Подразделение")
        verbose_name_plural = _("Подразделения")

    def localized_name(self, lang: str | None = None) -> str:
        from django.utils.translation import get_language

        lang = (lang or get_language() or "ru")[:2]
        return {"kk": self.name_kk, "en": self.name_en}.get(lang) or self.name

    def __str__(self) -> str:
        return self.localized_name()


class Category(models.Model):
    """Тип обращения. Задаёт подразделение-исполнителя и норматив SLA."""

    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name="categories", verbose_name=_("Подразделение"))
    code = models.SlugField(_("Код"), max_length=48, unique=True)
    name = models.CharField(_("Название"), max_length=120)
    name_kk = models.CharField(_("Название (қаз.)"), max_length=120, blank=True)
    name_en = models.CharField(_("Название (eng)"), max_length=120, blank=True)
    sla_hours = models.PositiveIntegerField(_("Срок решения, рабочих часов"), default=24)
    first_response_hours = models.PositiveIntegerField(_("Срок первого ответа, часов"), default=8)
    keywords = models.TextField(
        _("Ключевые слова"),
        blank=True,
        help_text=_("Через запятую, на любых языках. Используются базовым классификатором."),
    )
    is_active = models.BooleanField(_("Активна"), default=True)

    class Meta:
        ordering = ["department__name", "name"]
        verbose_name = _("Категория обращения")
        verbose_name_plural = _("Категории обращений")

    def localized_name(self) -> str:
        from django.utils.translation import get_language

        lang = (get_language() or "ru")[:2]
        return {"kk": self.name_kk, "en": self.name_en}.get(lang) or self.name

    def __str__(self) -> str:
        return f"{self.department.localized_name()} · {self.localized_name()}"


class TicketQuerySet(models.QuerySet):
    def open(self):
        return self.exclude(status__in=[Ticket.Status.RESOLVED, Ticket.Status.CLOSED])

    def overdue(self):
        return self.open().filter(due_at__lt=timezone.now())

    def visible_to(self, user):
        if user.is_superuser or user.role == user.Role.ADMIN:
            return self
        if user.role == user.Role.STAFF and user.department_id:
            return self.filter(department_id=user.department_id)
        return self.filter(author=user)


class Ticket(models.Model):
    class Status(models.TextChoices):
        NEW = "new", _("Новое")
        IN_PROGRESS = "in_progress", _("В работе")
        WAITING = "waiting", _("Ждёт ответа студента")
        RESOLVED = "resolved", _("Решено")
        CLOSED = "closed", _("Закрыто")

    class Priority(models.TextChoices):
        LOW = "low", _("Низкий")
        NORMAL = "normal", _("Обычный")
        HIGH = "high", _("Высокий")
        URGENT = "urgent", _("Срочный")

    PRIORITY_SLA_FACTOR = {"low": 1.5, "normal": 1.0, "high": 0.5, "urgent": 0.25}

    number = models.CharField(_("Номер"), max_length=16, unique=True, editable=False)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="tickets", verbose_name=_("Автор"))
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="tickets", verbose_name=_("Категория"))
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name="tickets", verbose_name=_("Подразделение"))
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_tickets",
        verbose_name=_("Исполнитель"),
    )
    subject = models.CharField(_("Тема"), max_length=160)
    description = models.TextField(_("Описание"), max_length=5000)
    status = models.CharField(_("Статус"), max_length=16, choices=Status.choices, default=Status.NEW, db_index=True)
    priority = models.CharField(_("Приоритет"), max_length=8, choices=Priority.choices, default=Priority.NORMAL)

    # Результат ИИ/базового классификатора — для прозрачности и замера качества (ЛЗ 12).
    suggested_category = models.ForeignKey(
        Category, on_delete=models.SET_NULL, null=True, blank=True, related_name="+", verbose_name=_("Предложенная категория")
    )
    suggestion_source = models.CharField(_("Источник подсказки"), max_length=32, blank=True)
    suggestion_confidence = models.FloatField(_("Уверенность подсказки"), null=True, blank=True)
    rerouted = models.BooleanField(_("Перенаправлено вручную"), default=False)

    created_at = models.DateTimeField(_("Создано"), auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(_("Обновлено"), auto_now=True)
    first_response_at = models.DateTimeField(_("Первый ответ"), null=True, blank=True)
    resolved_at = models.DateTimeField(_("Решено"), null=True, blank=True)
    closed_at = models.DateTimeField(_("Закрыто"), null=True, blank=True)
    due_at = models.DateTimeField(_("Срок по SLA"), null=True, blank=True, db_index=True)

    rating = models.PositiveSmallIntegerField(_("Оценка"), null=True, blank=True)
    rating_comment = models.CharField(_("Комментарий к оценке"), max_length=500, blank=True)

    objects = TicketQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("Обращение")
        verbose_name_plural = _("Обращения")
        indexes = [models.Index(fields=["department", "status"])]

    def __str__(self) -> str:
        return f"{self.number} — {self.subject}"

    def get_absolute_url(self) -> str:
        return reverse("helpdesk:detail", args=[self.number])

    # --- бизнес-логика ---------------------------------------------------
    def compute_due_at(self, start=None):
        start = start or self.created_at or timezone.now()
        factor = self.PRIORITY_SLA_FACTOR.get(self.priority, 1.0)
        return start + timedelta(hours=self.category.sla_hours * factor)

    def save(self, *args, **kwargs):
        creating = self.pk is None
        if not self.department_id and self.category_id:
            self.department_id = self.category.department_id
        super().save(*args, **kwargs)
        if creating:
            fields = []
            if not self.number:
                self.number = f"CH-{timezone.localdate().year}-{self.pk:05d}"
                fields.append("number")
            if not self.due_at:
                self.due_at = self.compute_due_at(self.created_at)
                fields.append("due_at")
            if fields:
                super().save(update_fields=fields)

    @property
    def is_open(self) -> bool:
        return self.status not in {self.Status.RESOLVED, self.Status.CLOSED}

    @property
    def is_overdue(self) -> bool:
        return bool(self.is_open and self.due_at and self.due_at < timezone.now())

    @property
    def sla_breached(self) -> bool:
        """Нарушен ли SLA (для закрытых — решено позже срока)."""
        if not self.due_at:
            return False
        end = self.resolved_at or timezone.now()
        return end > self.due_at

    @property
    def can_reopen(self) -> bool:
        return self.status == self.Status.RESOLVED and self.resolved_at and timezone.now() - self.resolved_at < timedelta(days=7)

    def time_left(self):
        if not self.due_at or not self.is_open:
            return None
        return self.due_at - timezone.now()


class TicketMessage(models.Model):
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="messages")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    body = models.TextField(_("Сообщение"), max_length=5000)
    is_internal = models.BooleanField(_("Внутренняя заметка"), default=False, help_text=_("Видна только сотрудникам"))
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"{self.ticket_id}: {self.body[:40]}"


def validate_attachment(file):
    ext = Path(file.name).suffix.lower().lstrip(".")
    if ext not in settings.ALLOWED_UPLOAD_EXTENSIONS:
        raise ValidationError(_("Недопустимый тип файла. Разрешены: %(ext)s") % {"ext": ", ".join(settings.ALLOWED_UPLOAD_EXTENSIONS)})
    if file.size > settings.MAX_UPLOAD_SIZE:
        raise ValidationError(_("Файл больше 5 МБ."))


def attachment_path(instance, filename):
    ext = Path(filename).suffix.lower()
    return f"tickets/{instance.ticket_id}/{timezone.now():%Y%m%d%H%M%S%f}{ext}"


class Attachment(models.Model):
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="attachments")
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    file = models.FileField(upload_to=attachment_path, validators=[validate_attachment])
    original_name = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return self.original_name


class TicketEvent(models.Model):
    """Журнал аудита: кто, когда и что изменил (НФТ-08)."""

    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="events")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    kind = models.CharField(max_length=32)
    old_value = models.CharField(max_length=120, blank=True)
    new_value = models.CharField(max_length=120, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    KIND_LABELS = {
        "created": _("создано"),
        "status": _("статус"),
        "reroute": _("перенаправлено"),
        "assign": _("назначено"),
        "priority": _("приоритет"),
        "rating": _("оценка"),
    }

    class Meta:
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"{self.kind}: {self.old_value} → {self.new_value}"

    @property
    def kind_display(self):
        return self.KIND_LABELS.get(self.kind, self.kind)


class CannedResponse(models.Model):
    """Шаблоны ответов сотрудников — ускоряют типовые ответы."""

    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name="canned_responses")
    title = models.CharField(_("Название"), max_length=120)
    body = models.TextField(_("Текст"))

    class Meta:
        ordering = ["title"]
        verbose_name = _("Шаблон ответа")
        verbose_name_plural = _("Шаблоны ответов")

    def __str__(self) -> str:
        return self.title
