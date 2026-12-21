from django.conf import settings
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path


def health(_request):
    return JsonResponse({"status": "ok", "version": settings.APP_VERSION})


urlpatterns = [
    path("api/health/", health),
    path("api/auth/", include("apps.accounts.urls")),
    path("api/", include("apps.core.urls")),
    path("api/projects/<int:project_id>/", include("apps.lookahead.urls")),
    path("api/projects/<int:project_id>/controls/", include("apps.controls.urls")),
    path("api/reports/", include("apps.reports.urls")),
]

if settings.ADMIN_ENABLED:  # move or switch off the Django admin with ADMIN_URL / ADMIN_ENABLED
    urlpatterns.append(path(settings.ADMIN_URL, admin.site.urls))
