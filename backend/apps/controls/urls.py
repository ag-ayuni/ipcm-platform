from django.urls import path

from . import views

urlpatterns = [
    path("constraints/", views.constraints),
    path("constraints/stats/", views.constraint_stats),
    path("management/", views.management),
    path("performance/", views.performance),
    path("constraints/sync/", views.constraint_sync),
    path("constraints/<int:pk>/", views.constraint_detail),
    path("constraints/<int:pk>/<str:action>/", views.constraint_action),
]
