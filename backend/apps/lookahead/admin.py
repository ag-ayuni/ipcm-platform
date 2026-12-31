from django.contrib import admin

from .models import AcceptanceCase, Activity, CaseEvent


@admin.register(Activity)
class ActivityAdmin(admin.ModelAdmin):
    list_display = ("activity_id", "name", "project", "status", "approval", "v4w", "v4m")
    list_filter = ("project", "status", "approval")
    search_fields = ("activity_id", "name")


class EventInline(admin.TabularInline):
    model = CaseEvent
    extra = 0


@admin.register(AcceptanceCase)
class CaseAdmin(admin.ModelAdmin):
    list_display = ("number", "project", "party", "horizon", "value", "risk", "step")
    list_filter = ("project", "step", "risk")
    inlines = [EventInline]
