from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _

from .forms import ProfileForm
from .models import User


class LoginView(auth_views.LoginView):
    template_name = "accounts/login.html"
    redirect_authenticated_user = True

    def get_context_data(self, **kwargs):
        from django.conf import settings

        ctx = super().get_context_data(**kwargs)
        ctx["demo_mode"] = getattr(settings, "DEMO_MODE", False)
        return ctx


def profile(request):
    form = ProfileForm(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, _("Профиль сохранён."))
        return redirect("accounts:profile")
    return render(request, "accounts/profile.html", {"form": form})


def directory(request):
    q = request.GET.get("q", "").strip()
    users = User.objects.filter(is_active=True).filter(Q(show_in_directory=True) | ~Q(role=User.Role.STUDENT)).select_related("department")
    if q:
        users = users.filter(Q(first_name__icontains=q) | Q(last_name__icontains=q) | Q(study_group__icontains=q) | Q(faculty__icontains=q))
    page = Paginator(users.order_by("last_name", "first_name"), 30).get_page(request.GET.get("page"))
    return render(request, "accounts/directory.html", {"page": page, "q": q})


def public_profile(request, username):
    visible = User.objects.filter(is_active=True).filter(Q(show_in_directory=True) | ~Q(role=User.Role.STUDENT) | Q(pk=request.user.pk))
    person = get_object_or_404(visible, username=username)
    return render(request, "accounts/public_profile.html", {"person": person})
