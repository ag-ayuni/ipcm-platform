from django.urls import path

from . import views

urlpatterns = [
    path("activities/", views.activities),
    path("activities/stats/", views.activity_stats),
    path("activities/gantt/", views.activity_gantt),
    path("activities/bulk/", views.activities_bulk),
    path("activities/<int:pk>/", views.activity_detail),
    path("activities/<int:pk>/<str:action>/", views.activity_action),
    path("summary/", views.summary),
    path("no-issue/", views.no_issue),
    path("no-issue/<str:action>/", views.no_issue),
    path("critical-path/", views.critical_path),
    path("versions/", views.versions),
    path("versions/compare/", views.version_compare),
    path("versions/<int:vid>/", views.version_detail),
    path("versions/<int:vid>/baseline/", views.version_baseline),
    path("cases/", views.cases),
    path("cases/not-escalated/", views.not_escalated),
    path("cases/<int:cid>/", views.case_detail),
    path("cases/<int:cid>/decide/", views.case_decide),
]
