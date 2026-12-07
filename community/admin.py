from django.contrib import admin

from .models import Post, Report, Section, Topic

admin.site.register(Section)


@admin.register(Topic)
class TopicAdmin(admin.ModelAdmin):
    list_display = ["title", "section", "author", "is_pinned", "is_locked", "is_hidden", "created_at"]
    list_filter = ["section", "is_hidden"]


admin.site.register(Post)


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ["reason", "reporter", "post", "is_resolved", "created_at"]
    list_filter = ["is_resolved"]
