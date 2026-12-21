from django.urls import path

from . import templates_xlsx, views

urlpatterns = [
    path("meta/", views.meta),
    path("portfolio/", views.portfolio),
    path("inbox/", views.inbox),
    path("notifications/", views.notifications),
    path("alerts/", views.alerts),
    path("projects/", views.projects),
    path("projects/<int:project_id>/", views.project_detail),
    path("projects/<int:project_id>/unlock/", views.project_unlock),
    path("projects/<int:project_id>/team/", views.project_team),
    path("projects/<int:project_id>/team/<int:user_id>/", views.project_team_member),
    path("projects/<int:project_id>/imports/", views.imports),
    path("projects/<int:project_id>/audit/", views.audit_log),
    path("audit/", views.audit_trail),
    path("audit/verify/", views.audit_verify),
    path("users/", views.users),
    path("users/<int:user_id>/", views.user_detail),
    path("lookups/", views.lookup_lists),
    path("lookups/<slug:key>/values/", views.lookup_values),
    path("lookups/<slug:key>/reorder/", views.lookup_reorder),
    path("lookup-values/<int:pk>/", views.lookup_value),
    path("lookup-values/<int:pk>/rename/", views.lookup_value_rename),
    path("settings/", views.system_settings),
    path("data-rules/", views.data_rules),
    path("templates/<slug:kind>.xlsx", templates_xlsx.template),
    path("projects/<int:project_id>/quality/", views.data_quality),
]
