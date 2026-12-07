from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _


class Article(models.Model):
    """Статья базы знаний. Цель — решить вопрос без обращения (self-service)."""

    class Language(models.TextChoices):
        KK = "kk", "Қазақша"
        RU = "ru", "Русский"
        EN = "en", "English"

    slug = models.SlugField(_("Адрес"), max_length=120, unique=True)
    title = models.CharField(_("Заголовок"), max_length=200)
    summary = models.CharField(_("Кратко"), max_length=300, blank=True)
    body = models.TextField(_("Текст"))
    language = models.CharField(_("Язык"), max_length=2, choices=Language.choices, default=Language.RU)
    department = models.ForeignKey(
        "helpdesk.Department", on_delete=models.SET_NULL, null=True, blank=True, related_name="articles", verbose_name=_("Подразделение")
    )
    tags = models.CharField(_("Теги"), max_length=255, blank=True, help_text=_("Через запятую"))
    is_published = models.BooleanField(_("Опубликовано"), default=True)
    views = models.PositiveIntegerField(default=0)
    helpful_yes = models.PositiveIntegerField(default=0)
    helpful_no = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")

    class Meta:
        ordering = ["title"]
        verbose_name = _("Статья базы знаний")
        verbose_name_plural = _("База знаний")

    def __str__(self) -> str:
        return self.title

    def get_absolute_url(self) -> str:
        return reverse("knowledge:article", args=[self.slug])

    @property
    def helpful_ratio(self):
        total = self.helpful_yes + self.helpful_no
        return round(100 * self.helpful_yes / total) if total else None
