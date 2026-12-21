from django.contrib import admin

from .models import AuditLog, ImportBatch, LookupList, LookupValue, Notification, Project, SystemSetting

admin.site.site_header = "IPCM administration"


class ValueInline(admin.TabularInline):
    model = LookupValue
    extra = 0


@admin.register(LookupList)
class LookupListAdmin(admin.ModelAdmin):
    list_display = ("label", "key", "group", "locked")
    inlines = [ValueInline]


admin.site.register(Project)
admin.site.register(SystemSetting)
admin.site.register(Notification)
admin.site.register(ImportBatch)


@admin.register(AuditLog)
class AuditAdmin(admin.ModelAdmin):
    list_display = ("created_at", "project", "user", "role", "entity", "entity_id", "action")
    list_filter = ("entity", "project")
