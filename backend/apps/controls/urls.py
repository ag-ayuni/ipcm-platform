from django.urls import path

from . import views

urlpatterns = [
    path("constraints/", views.constraints),
    path("constraints/stats/", views.constraint_stats),
    path("management/", views.management),
    path("performance/", views.performance),
    path("journeys/", views.journeys),
    path("constraints/sync/", views.constraint_sync),
    path("constraints/<int:pk>/", views.constraint_detail),
    path("constraints/<int:pk>/<str:action>/", views.constraint_action),
    path("tasks/", views.tasks),
    path("tasks/candidates/", views.task_candidates),
    path("tasks/<int:pk>/", views.task_detail),
    path("tasks/<int:pk>/subtasks/<int:sid>/", views.subtask_action),
    path("tasks/<int:pk>/<str:action>/", views.task_action),
]
