from django.urls import path

from . import views

urlpatterns = [
    path("login/", views.login),
    path("refresh/", views.RefreshView.as_view()),
    path("logout/", views.logout),
    path("me/", views.me),
    path("change-password/", views.change_password),
]
