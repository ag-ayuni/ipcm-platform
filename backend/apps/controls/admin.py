from django.contrib import admin

from .models import Constraint, ConstraintEvent


@admin.register(Constraint)
class ConstraintAdmin(admin.ModelAdmin):
    list_display = ("number", "project", "title", "category", "owner_party", "required_by", "status", "priority")
    list_filter = ("project", "status", "category", "source")
    search_fields = ("number", "title")


admin.site.register(ConstraintEvent)
