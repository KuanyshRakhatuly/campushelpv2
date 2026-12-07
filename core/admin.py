from django.contrib import admin

from .models import Announcement, Notification


@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = ["title", "audience", "audience_value", "department", "is_pinned", "published_at"]
    list_filter = ["audience", "department"]


admin.site.register(Notification)
