from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import ProjectMembership, User


class MembershipInline(admin.TabularInline):
    model = ProjectMembership
    extra = 0


@admin.register(User)
class IPCMUserAdmin(UserAdmin):
    list_display = ("full_name", "email", "job_title", "global_role", "is_active")
    list_filter = ("global_role", "is_active", "business_unit")
    search_fields = ("full_name", "email")
    ordering = ("full_name",)
    fieldsets = UserAdmin.fieldsets + (("IPCM", {"fields": ("full_name", "job_title", "business_unit", "global_role", "theme")}),)
    inlines = [MembershipInline]
