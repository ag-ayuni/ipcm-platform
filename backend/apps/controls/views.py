from django.db.models import Sum
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view
from apps.core.perf import cached
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.core.access import constraint_q, is_portfolio, project_and_role, require, scope
from apps.core.pagination import StandardPagination

from . import services as svc
from .models import Constraint


def _single(project):
    require(not is_portfolio(project), "Open a single project to make changes — the All projects view is read-only.")


@api_view(["GET", "POST"])
@cached("user")
def constraints(request, project_id):
    project, role = project_and_role(request, project_id)
    if request.method == "POST":
        _single(project)
        c = svc.create(project, request.data, request.user, role)
        return Response(svc.c_dict(c, True), status=201)
    qs = svc.queryset(project, request.query_params, request.user)
    tot = qs.aggregate(v4w=Sum("v4w"), v4m=Sum("v4m")) if not request.query_params.get("q") else {"v4w": None, "v4m": None}
    pager = StandardPagination()
    page = pager.paginate_queryset(qs, request)
    resp = pager.get_paginated_response([svc.c_dict(c) for c in page])
    resp.data.update({"role": role, "can_edit": svc.can_edit(role), "can_manage": svc.can_manage(role),
                      "totals": {k: float(v or 0) for k, v in tot.items()}})
    return resp


@api_view(["GET"])
@cached("role")
def management(request, project_id):
    """Constraints Management: constraint → its remarks (one constraint each) → activities."""
    project, role = project_and_role(request, project_id)
    return Response({**svc.constraints_report(project, request.query_params), "role": role})


@api_view(["GET"])
@cached("role")
def performance(request, project_id):
    """Constraint Clearance Performance — per week or month, any period against any other, per responsible party and per action."""
    project, role = project_and_role(request, project_id)
    return Response({**svc.performance(project, request.query_params), "role": role})


@api_view(["GET"])
@cached("role")
def constraint_stats(request, project_id):
    project, role = project_and_role(request, project_id)
    return Response(svc.kpis(project))


@api_view(["POST"])
def constraint_sync(request, project_id):
    project, role = project_and_role(request, project_id)
    _single(project)
    require(svc.can_manage(role), "Your role does not run a synchronisation.")
    return Response(svc.sync_all(project, request.user, role))


@api_view(["GET", "PATCH"])
def constraint_detail(request, project_id, pk):
    project, role = project_and_role(request, project_id)
    c = get_object_or_404(Constraint.objects.select_related("project", "owner_user", "verified_by", "created_by").filter(constraint_q(project)), pk=pk, **scope(project))
    if request.method == "PATCH":
        _single(project)
        svc.update(c, request.data, request.user, role)
        c.refresh_from_db()
    out = svc.c_dict(c, True)
    out["activities"] = [svc.line_dict(l) for l in c.lines.select_related("activity", "closed_by").order_by("status", "action_date", "activity__activity_id")[:500]]
    out["n_activities"] = c.lines.count()
    out["lines_open"] = c.lines.filter(status="open").count()
    out["lines_closed"] = out["n_activities"] - out["lines_open"]
    rel = c.lines.filter(status="closed").aggregate(v4w=Sum("released_v4w"), v4m=Sum("released_v4m"))
    out["released"] = {k: float(v or 0) for k, v in rel.items()}
    out["role"] = role
    out["can_edit"] = (svc.can_edit(role) or c.owner_user_id == request.user.id) and not is_portfolio(project)
    out["can_manage"] = svc.can_manage(role) and not is_portfolio(project)
    out["is_owner"] = c.owner_user_id == request.user.id
    out["lifecycle"] = svc.LIFECYCLE
    return Response(out)


@api_view(["POST"])
def constraint_action(request, project_id, pk, action):
    project, role = project_and_role(request, project_id)
    _single(project)
    c = get_object_or_404(Constraint.objects.filter(constraint_q(project)), pk=pk, project=project)
    svc.act(c, action, request.data, request.user, role)
    return Response(svc.c_dict(c, True))


@api_view(["GET"])
def planning(request, project_id):
    project, role = project_and_role(request, project_id)
    return Response({**svc.hierarchy(project), "role": role})
