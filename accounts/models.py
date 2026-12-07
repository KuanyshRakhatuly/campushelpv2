from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.translation import gettext_lazy as _


class User(AbstractUser):
    """Пользователь CampusHelp. Роль определяет, что человек видит и может делать."""

    class Role(models.TextChoices):
        STUDENT = "student", _("Студент")
        STAFF = "staff", _("Сотрудник службы")
        TEACHER = "teacher", _("Преподаватель")
        ADMIN = "admin", _("Администратор")

    role = models.CharField(_("Роль"), max_length=16, choices=Role.choices, default=Role.STUDENT)
    middle_name = models.CharField(_("Отчество"), max_length=150, blank=True)
    student_id = models.CharField(_("ID студента"), max_length=32, blank=True)
    faculty = models.CharField(_("Факультет"), max_length=120, blank=True)
    study_group = models.CharField(_("Группа"), max_length=32, blank=True)
    course_year = models.PositiveSmallIntegerField(_("Курс"), null=True, blank=True)
    department = models.ForeignKey(
        "helpdesk.Department",
        verbose_name=_("Подразделение"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="members",
        help_text=_("Для сотрудников: подразделение, обращения которого они обрабатывают."),
    )
    bio = models.CharField(_("О себе"), max_length=280, blank=True)
    show_in_directory = models.BooleanField(_("Показывать меня в списке студентов"), default=True)

    class Meta:
        verbose_name = _("Пользователь")
        verbose_name_plural = _("Пользователи")

    @property
    def is_student(self) -> bool:
        return self.role == self.Role.STUDENT

    @property
    def is_service_staff(self) -> bool:
        return self.role in {self.Role.STAFF, self.Role.ADMIN} or self.is_superuser

    @property
    def display_name(self) -> str:
        full = f"{self.last_name} {self.first_name}".strip()
        return full or self.username

    def __str__(self) -> str:
        return self.display_name
