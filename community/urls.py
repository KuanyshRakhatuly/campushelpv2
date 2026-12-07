from django.urls import path

from . import views

app_name = "community"

urlpatterns = [
    path("", views.index, name="index"),
    path("s/<slug:slug>/", views.section, name="section"),
    path("s/<slug:slug>/new/", views.topic_create, name="topic_create"),
    path("t/<int:pk>/", views.topic_detail, name="topic"),
    path("t/<int:pk>/moderate/", views.moderate, name="moderate"),
    path("p/<int:pk>/like/", views.post_like, name="like"),
    path("p/<int:pk>/solution/", views.mark_solution, name="solution"),
    path("p/<int:pk>/report/", views.report, name="report"),
]
