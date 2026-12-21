from django.urls import path

from . import views

urlpatterns = [
    path("portfolio.xlsx", views.portfolio_report),
    path("audit.xlsx", views.audit_report),
    path("<int:project_id>/lookahead.xlsx", views.lookahead_report),
    path("<int:project_id>/summary.xlsx", views.summary_report),
    path("<int:project_id>/acceptance.xlsx", views.acceptance_report),
    path("<int:project_id>/constraints.xlsx", views.constraints_report),
    path("<int:project_id>/constraints-management.xlsx", views.management_xlsx),
    path("<int:project_id>/performance.xlsx", views.performance_xlsx),
    path("<int:project_id>/plan-compare.xlsx", views.plan_compare_xlsx),
]
