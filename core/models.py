from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class Announcement(models.Model):
    class Audience(models.TextChoices):
        ALL = "all", _("Все")
        FACULTY = "faculty", _("Факультет")
        GROUP = "group", _("Группа")
        COURSE = "course", _("Курс")

    title = models.CharField(_("Заголовок"), max_length=200)
    body = models.TextField(_("Текст"))
    audience = models.CharField(_("Аудитория"), max_length=16, choices=Audience.choices, default=Audience.ALL)
    audience_value = models.CharField(
        _("Значение аудитории"), max_length=120, blank=True, help_text=_("Название факультета, группы или номер курса")
    )
    department = models.ForeignKey(
        "helpdesk.Department", on_delete=models.SET_NULL, null=True, blank=True, verbose_name=_("От подразделения")
    )
    is_pinned = models.BooleanField(_("Закреплено"), default=False)
    published_at = models.DateTimeField(_("Опубликовано"), default=timezone.now)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")

    class Meta:
        ordering = ["-is_pinned", "-published_at"]
        verbose_name = _("Объявление")
        verbose_name_plural = _("Объявления")

    def __str__(self) -> str:
        return self.title

    @classmethod
    def for_user(cls, user):
        qs = cls.objects.filter(published_at__lte=timezone.now())
        if user.is_service_staff:
            return qs
        q = models.Q(audience=cls.Audience.ALL)
        if user.faculty:
            q |= models.Q(audience=cls.Audience.FACULTY, audience_value__iexact=user.faculty)
        if user.study_group:
            q |= models.Q(audience=cls.Audience.GROUP, audience_value__iexact=user.study_group)
        if user.course_year:
            q |= models.Q(audience=cls.Audience.COURSE, audience_value=str(user.course_year))
        return qs.filter(q)


class Notification(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    text = models.CharField(max_length=255)
    url = models.CharField(max_length=255, blank=True)
    is_read = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.text

    @classmethod
    def send(cls, user, text, url=""):
        return cls.objects.create(user=user, text=str(text)[:255], url=url)
