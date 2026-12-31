from django.db.models import Sum
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view
from apps.core.perf import cached
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.core.access import can, constraint_q, department_bound, is_portfolio, project_and_role, require, scope
from apps.core.pagination import StandardPagination

from . import services as svc
from . import workflow as wf


def _dept_params(request, role):
    """Head Office Focal Point / Head of Department: their own department only."""
    if department_bound(request.user, role):
        p = request.query_params.copy()
        p["owner_party"] = request.user.department
        return p, request.user.department
    return request.query_params, None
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
    params, dept = _dept_params(request, role)
    qs = svc.queryset(project, params, request.user)
    if params.get("request") in ("closure", "not_ours", "tasks", "any"):
        qs = qs.filter(requests__status="pending", **({} if params["request"] == "any" else {"requests__kind": params["request"]})).distinct()
    tot = qs.aggregate(v4w=Sum("v4w"), v4m=Sum("v4m")) if not request.query_params.get("q") else {"v4w": None, "v4m": None}
    pager = StandardPagination()
    page = pager.paginate_queryset(qs, request)
    resp = pager.get_paginated_response([svc.c_dict(c) for c in page])
    resp.data.update({"role": role, "can_edit": svc.can_edit(role), "can_manage": svc.can_manage(role), "department": dept,
                      "totals": {k: float(v or 0) for k, v in tot.items()}})
    return resp


@api_view(["GET"])
@cached("user")
def management(request, project_id):
    """Constraints Management: constraint → its remarks (one constraint each) → activities."""
    project, role = project_and_role(request, project_id)
    params, dept = _dept_params(request, role)
    out = svc.constraints_report(project, params)
    pend = {r["constraint_id"]: r["kind"] for r in wf.ConstraintRequest.objects.filter(status="pending", constraint__project__in=project.ids if is_portfolio(project) else [project.pk])
            .values("constraint_id", "kind")}
    for c in out.get("constraints", []):
        c["request"] = pend.get(c.get("constraint"))
    return Response({**out, "role": role, "department": dept, "can_manage": svc.can_manage(role)})


@api_view(["GET"])
@cached("role")
def performance(request, project_id):
    """Constraint Clearance Performance — per week or month, any period against any other, per responsible party and per action."""
    project, role = project_and_role(request, project_id)
    return Response({**svc.performance(project, request.query_params), "role": role})


@api_view(["GET"])
def journeys(request, project_id):
    """Guided journeys (6.19): the 4-month look-ahead → released constraint cycle and the No Issue confirmation cycle, on live data."""
    from . import journeys as J
    project, role = project_and_role(request, project_id)
    require(not is_portfolio(project), "Guided journeys follow one project — choose a project in Project scope.")
    return Response({**J.journeys(project, request.user, role, request.query_params), "role": role})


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
    if department_bound(request.user, role) and c.owner_party != request.user.department:
        from rest_framework.exceptions import NotFound
        raise NotFound("This constraint is not assigned to your department.")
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
    out["can_edit"] = (svc.can_edit_c(c, request.user, role) or c.owner_user_id == request.user.id) and not is_portfolio(project)
    out["can_comment"] = (svc.can_comment(c, request.user, role) or c.owner_user_id == request.user.id) and not is_portfolio(project)
    out["can_manage"] = svc.can_manage(role) and not is_portfolio(project)
    out["is_owner"] = c.owner_user_id == request.user.id
    out["lifecycle"] = svc.LIFECYCLE
    out["workflow"] = wf.workflow_dict(c, request.user, role) if not is_portfolio(project) else None
    from . import tasks as T
    out["tasks"] = [T.task_dict(t) for t in c.tasks.select_related("project", "constraint", "assignee", "completed_by").order_by("created_at")]
    out["can_add_task"] = T.can_create(c, request.user, role) and not is_portfolio(project)
    out["facts"] = T.constraint_facts(c)
    from apps.core.services import department_team
    out["owner_people"] = department_team(project, c.owner_party).count() if c.owner_party not in T.UNSET else 0
    return Response(out)


@api_view(["POST"])
def constraint_action(request, project_id, pk, action):
    project, role = project_and_role(request, project_id)
    _single(project)
    c = get_object_or_404(Constraint.objects.filter(constraint_q(project)), pk=pk, project=project)
    if department_bound(request.user, role) and c.owner_party != request.user.department:
        from rest_framework.exceptions import NotFound
        raise NotFound("This constraint is not assigned to your department.")
    svc.act(c, action, request.data, request.user, role)
    return Response(svc.c_dict(c, True))


@api_view(["GET"])
def planning(request, project_id):
    project, role = project_and_role(request, project_id)
    return Response({**svc.hierarchy(project), "role": role})


# ---------------------------------------------------------------- Clearance Task Register (tasks, 6.16)
def _task_qs(project, request, role):
    from django.db.models import Q
    from .models import ConstraintTask
    from .tasks import OPEN
    qs = ConstraintTask.objects.filter(**({"project_id__in": project.ids} if is_portfolio(project) else {"project": project})).select_related(
        "project", "constraint", "assignee", "completed_by")
    p = request.query_params
    if department_bound(request.user, role):
        qs = qs.filter(department=request.user.department)
    st = p.get("status")
    if st == "active":
        qs = qs.filter(status__in=OPEN)
    elif st:
        qs = qs.filter(status=st)
    if p.get("department"):
        qs = qs.filter(department=p["department"])
    if p.get("assignee") == "me":
        qs = qs.filter(assignee=request.user)
    elif p.get("assignee") == "none":
        qs = qs.filter(assignee__isnull=True)
    elif str(p.get("assignee") or "").isdigit():
        qs = qs.filter(assignee_id=int(p["assignee"]))
    if p.get("overdue") == "1":
        from .tasks import today
        qs = qs.filter(status__in=OPEN, due_date__lt=today())
    if p.get("constraint") and str(p["constraint"]).isdigit():
        qs = qs.filter(constraint_id=int(p["constraint"]))
    if p.get("priority"):
        qs = qs.filter(priority=p["priority"])
    q = (p.get("q") or "").strip()
    if q:
        qs = qs.filter(Q(number__icontains=q) | Q(title__icontains=q) | Q(constraint__number__icontains=q) | Q(constraint__title__icontains=q)
                       | Q(assignee__full_name__icontains=q))
    order = {"due_date": "due_date", "-due_date": "-due_date", "progress": "progress", "-progress": "-progress", "number": "number", "-number": "-number",
             "assignee": "assignee__full_name", "-assignee": "-assignee__full_name"}.get(p.get("ordering") or "", None)
    return qs.order_by(order, "id") if order else qs.order_by("status", "due_date", "id")


@api_view(["GET", "POST"])
def tasks(request, project_id):
    """GET the Clearance Task Register; POST one task for a constraint ({constraint, …}) or one for every open constraint without an
    open task ({constraints: [ids]} or {all_open: true, filters}). Task managers only."""
    from . import tasks as T
    project, role = project_and_role(request, project_id)
    if request.method == "POST":
        _single(project)
        d = request.data
        if d.get("constraints") or d.get("all_open"):
            qs = Constraint.objects.filter(project=project, status="open").filter(constraint_q(project))
            if d.get("all_open"):
                params = d.get("filters") or {}
                if params.get("owner_party"):
                    qs = qs.filter(owner_party=params["owner_party"])
            else:
                qs = qs.filter(pk__in=[int(i) for i in d["constraints"] if str(i).isdigit()])
            made, skipped = T.create_many(project, list(qs), d, request.user, role)
            return Response({"created": len(made), "skipped": skipped, "tasks": [T.task_dict(t) for t in made]}, status=201)
        c = get_object_or_404(Constraint.objects.filter(constraint_q(project)), pk=d.get("constraint"), project=project)
        t = T.create(c, d, request.user, role)
        return Response(T.task_dict(t, request.user, role, True), status=201)
    qs = _task_qs(project, request, role)
    pager = StandardPagination()
    page = pager.paginate_queryset(qs, request)
    resp = pager.get_paginated_response([T.task_dict(t) for t in page])
    base = _task_qs(project, type("R", (), {"query_params": {}, "user": request.user})(), role)
    dept = T.my_department(request.user, project, role) if not is_portfolio(project) else ""
    resp.data.update({"stats": T.stats(base), "can_create": bool(can(role, "manage_tasks") and dept), "my_department": dept,
                      "statuses": [list(x) for x in T.ConstraintTask.STATUS], "priorities": [x[0] for x in T.ConstraintTask.PRIORITY]})
    return resp


@api_view(["GET", "PATCH"])
def task_detail(request, project_id, pk):
    from . import tasks as T
    project, role = project_and_role(request, project_id)
    t = get_object_or_404(T.ConstraintTask.objects.select_related("project", "constraint", "assignee"), pk=pk, **scope(project))
    if department_bound(request.user, role) and t.department != request.user.department:
        from rest_framework.exceptions import NotFound
        raise NotFound("This task is not of your department.")
    if request.method == "PATCH":
        _single(project)
        T.update(t, request.data, request.user, role)
        t.refresh_from_db()
    return Response(T.task_dict(t, request.user, role, True))


@api_view(["POST"])
def task_action(request, project_id, pk, action):
    from . import tasks as T
    project, role = project_and_role(request, project_id)
    _single(project)
    t = get_object_or_404(T.ConstraintTask.objects.select_related("project", "constraint", "assignee"), pk=pk, project=project)
    if action == "progress":
        t = T.progress(t, request.data, request.user, role)
    elif action == "cancel":
        t = T.cancel(t, request.data, request.user, role)
    elif action == "subtasks":
        T.add_subtask(t, request.data, request.user, role)
    else:
        raise ValidationError("Unknown action")
    sent = getattr(t, "closure_requested", False)
    t.refresh_from_db()
    out = T.task_dict(t, request.user, role, True)
    out["closure_requested"] = sent
    return Response(out)


@api_view(["POST"])
def subtask_action(request, project_id, pk, sid):
    """Progress of a subtask ({progress, note, completed_date}); edit ({title, start_date, due_date, assignee, weight}) or
    cancel ({action: "cancel", note}) by the task's assignee or department."""
    from . import tasks as T
    project, role = project_and_role(request, project_id)
    _single(project)
    t = get_object_or_404(T.ConstraintTask.objects.select_related("project", "constraint", "assignee"), pk=pk, project=project)
    s = get_object_or_404(T.SubTask.objects.select_related("task__project", "task__constraint", "assignee"), pk=sid, task=t)
    T.update_subtask(s, request.data, request.user, role)
    t.refresh_from_db()
    return Response(T.task_dict(t, request.user, role, True))


@api_view(["GET"])
def task_candidates(request, project_id):
    """People who can be assigned a task: the department's members on the project, then the rest of the team."""
    from . import tasks as T
    project, role = project_and_role(request, project_id)
    _single(project)
    dept, rest = T.candidates(project, request.query_params.get("department", ""))
    row = lambda u, d: {"id": u.id, "name": u.full_name, "job_title": u.job_title, "department_member": d}  # noqa: E731
    return Response({"department": [row(u, True) for u in dept], "others": [row(u, False) for u in rest]})
