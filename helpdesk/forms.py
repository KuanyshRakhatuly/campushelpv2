from django import forms
from django.utils.translation import gettext_lazy as _

from .models import Category, Ticket, validate_attachment


class CategoryChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return f"{obj.department.localized_name()} — {obj.localized_name()}"


class TicketCreateForm(forms.Form):
    category = CategoryChoiceField(
        queryset=Category.objects.filter(is_active=True).select_related("department"),
        required=False,
        label=_("Категория"),
        empty_label=_("Не знаю — определить автоматически"),
    )
    subject = forms.CharField(label=_("Тема"), max_length=160, widget=forms.TextInput(attrs={"autocomplete": "off"}))
    description = forms.CharField(
        label=_("Опишите ситуацию"),
        max_length=5000,
        widget=forms.Textarea(attrs={"rows": 6}),
        help_text=_("Не указывайте ИИН, номера карт и пароли — сотрудник запросит их при необходимости."),
    )
    priority = forms.ChoiceField(label=_("Срочность"), choices=Ticket.Priority.choices, initial=Ticket.Priority.NORMAL)
    attachment = forms.FileField(label=_("Файл (PDF, JPG, PNG, DOCX, до 5 МБ)"), required=False, validators=[validate_attachment])

    def clean_priority(self):
        # Студент не может сам поставить «Срочный»: это решает сотрудник.
        value = self.cleaned_data["priority"]
        return Ticket.Priority.HIGH if value == Ticket.Priority.URGENT else value


class ReplyForm(forms.Form):
    body = forms.CharField(label=_("Сообщение"), max_length=5000, widget=forms.Textarea(attrs={"rows": 4}))
    is_internal = forms.BooleanField(label=_("Внутренняя заметка (не видна студенту)"), required=False)
    attachment = forms.FileField(label=_("Файл"), required=False, validators=[validate_attachment])


class StaffUpdateForm(forms.Form):
    status = forms.ChoiceField(label=_("Статус"), choices=Ticket.Status.choices)
    priority = forms.ChoiceField(label=_("Приоритет"), choices=Ticket.Priority.choices)
    category = CategoryChoiceField(queryset=Category.objects.filter(is_active=True).select_related("department"), label=_("Категория"))
    assignee = forms.ModelChoiceField(queryset=None, required=False, label=_("Исполнитель"), empty_label=_("— не назначен —"))

    def __init__(self, *args, ticket=None, **kwargs):
        super().__init__(*args, **kwargs)
        from accounts.models import User

        self.fields["assignee"].queryset = (
            User.objects.filter(department=ticket.department, is_active=True) if ticket else User.objects.none()
        )
        self.fields["assignee"].label_from_instance = lambda u: u.display_name


class RatingForm(forms.Form):
    rating = forms.TypedChoiceField(
        label=_("Оценка"), coerce=int, choices=[(i, "★" * i) for i in range(5, 0, -1)], widget=forms.RadioSelect
    )
    rating_comment = forms.CharField(label=_("Комментарий"), max_length=500, required=False)
