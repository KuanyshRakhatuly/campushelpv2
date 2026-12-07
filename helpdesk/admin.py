from django.contrib import admin

from .models import Attachment, CannedResponse, Category, Department, Ticket, TicketEvent, TicketMessage


class CategoryInline(admin.TabularInline):
    model = Category
    extra = 0
    fields = ["code", "name", "name_kk", "name_en", "sla_hours", "first_response_hours", "is_active"]


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ["name", "code", "location", "working_hours", "email"]
    inlines = [CategoryInline]


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "department", "sla_hours", "first_response_hours", "is_active"]
    list_filter = ["department", "is_active"]


class MessageInline(admin.TabularInline):
    model = TicketMessage
    extra = 0
    readonly_fields = ["author", "created_at"]


class EventInline(admin.TabularInline):
    model = TicketEvent
    extra = 0
    readonly_fields = ["actor", "kind", "old_value", "new_value", "created_at"]
    can_delete = False


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ["number", "subject", "department", "status", "priority", "author", "assignee", "due_at"]
    list_filter = ["status", "priority", "department", "suggestion_source"]
    search_fields = ["number", "subject", "author__last_name"]
    readonly_fields = ["number", "created_at", "updated_at", "suggested_category", "suggestion_source", "suggestion_confidence"]
    inlines = [MessageInline, EventInline]


admin.site.register(CannedResponse)
admin.site.register(Attachment)
