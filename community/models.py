from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _


class Section(models.Model):
    slug = models.SlugField(max_length=48, unique=True)
    name = models.CharField(_("Название"), max_length=80)
    name_kk = models.CharField(_("Название (қаз.)"), max_length=80, blank=True)
    name_en = models.CharField(_("Название (eng)"), max_length=80, blank=True)
    description = models.CharField(_("Описание"), max_length=200, blank=True)
    icon = models.CharField(max_length=8, blank=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "name"]
        verbose_name = _("Раздел сообщества")
        verbose_name_plural = _("Разделы сообщества")

    def localized_name(self) -> str:
        from django.utils.translation import get_language

        lang = (get_language() or "ru")[:2]
        return {"kk": self.name_kk, "en": self.name_en}.get(lang) or self.name

    def __str__(self) -> str:
        return self.localized_name()


class Topic(models.Model):
    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name="topics")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="topics")
    title = models.CharField(_("Заголовок"), max_length=160)
    body = models.TextField(_("Текст"), max_length=5000)
    is_pinned = models.BooleanField(_("Закреплено"), default=False)
    is_locked = models.BooleanField(_("Закрыто для ответов"), default=False)
    is_hidden = models.BooleanField(_("Скрыто модератором"), default=False)
    solved_post = models.ForeignKey("Post", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    last_activity_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-is_pinned", "-last_activity_at"]
        verbose_name = _("Тема")
        verbose_name_plural = _("Темы")

    def __str__(self) -> str:
        return self.title

    def get_absolute_url(self) -> str:
        return reverse("community:topic", args=[self.pk])


class Post(models.Model):
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE, related_name="posts")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="posts")
    body = models.TextField(_("Ответ"), max_length=5000)
    is_hidden = models.BooleanField(default=False)
    likes = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name="liked_posts", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self) -> str:
        return self.body[:60]


class Report(models.Model):
    """Жалоба на сообщение — для модерации сообщества."""

    post = models.ForeignKey(Post, on_delete=models.CASCADE, null=True, blank=True, related_name="reports")
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE, null=True, blank=True, related_name="reports")
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    reason = models.CharField(_("Причина"), max_length=200)
    is_resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("Жалоба")
        verbose_name_plural = _("Жалобы")

    def __str__(self) -> str:
        return self.reason
