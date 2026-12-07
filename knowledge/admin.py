from django.contrib import admin

from .models import Article


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ["title", "department", "language", "is_published", "views", "helpful_yes", "helpful_no", "updated_at"]
    list_filter = ["department", "language", "is_published"]
    search_fields = ["title", "body", "tags"]
    prepopulated_fields = {"slug": ["title"]}

    def save_model(self, request, obj, form, change):
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)
