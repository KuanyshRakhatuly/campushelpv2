from django.contrib import admin
from django.contrib.auth.decorators import login_not_required
from django.urls import include, path
from django.views.i18n import set_language

admin.site.site_header = "CampusHelp — администрирование"
admin.site.site_title = "CampusHelp"

urlpatterns = [
    path("i18n/setlang/", login_not_required(set_language), name="set_language"),
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("tickets/", include("helpdesk.urls")),
    path("kb/", include("knowledge.urls")),
    path("community/", include("community.urls")),
    path("messages/", include("messaging.urls")),
    path("", include("core.urls")),
]

# Вложения НЕ раздаются как статика: только через helpdesk:attachment с проверкой прав (модель угроз, I-01).
