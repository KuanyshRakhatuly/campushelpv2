from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ["username", "last_name", "first_name", "role", "department", "study_group", "is_active"]
    list_filter = ["role", "department", "faculty", "is_active"]
    fieldsets = BaseUserAdmin.fieldsets + (
        (
            "CampusHelp",
            {
                "fields": [
                    "role",
                    "middle_name",
                    "student_id",
                    "faculty",
                    "study_group",
                    "course_year",
                    "department",
                    "bio",
                    "show_in_directory",
                ]
            },
        ),
    )
