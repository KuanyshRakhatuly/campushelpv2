from django.urls import path

from . import views

app_name = "helpdesk"

urlpatterns = [
    path("", views.ticket_list, name="list"),
    path("new/", views.ticket_create, name="create"),
    path("services/", views.services_catalog, name="catalog"),
    path("stats/", views.stats, name="stats"),
    path("api/classify/", views.classify_api, name="classify_api"),
    path("<str:number>/", views.ticket_detail, name="detail"),
    path("<str:number>/reply/", views.ticket_reply, name="reply"),
    path("<str:number>/update/", views.ticket_staff_update, name="staff_update"),
    path("<str:number>/action/", views.ticket_student_action, name="student_action"),
    path("<str:number>/files/<int:pk>/", views.attachment_download, name="attachment"),
]
