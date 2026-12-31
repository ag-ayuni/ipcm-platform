from datetime import date
from decimal import Decimal

from django.db.models import Count, F, Q, Sum
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view
from apps.core.perf import cached
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.core import datarules as dr
from apps.accounts import roles as R
from apps.core.access import STEP_PERM, can, can_add_lookup_value, project_and_role, require, scope, sched_q, shown, shown_schedules
from apps.core.excel import to_date
from apps.core.pagination import StandardPagination
from apps.core.services import history

from . import noissue as ni


def _single(project):
    require(not getattr(project, "is_portfolio", False), "Open a single project to make changes — the All projects view is read-only.")
from . import services as svc
from .models import CKEYS, CLABEL, CONSTRAINT_COLUMNS, COWNER, HORIZONS, IMPORTED_FIELDS, MANUAL_FIELDS, AcceptanceCase, Activity, PlanVersion

SORTABLE = {"wbs_major", "wbs_sub", "activity_id", "name", "budget", "v4w", "v4m", "start", "finish", "status", "action_by", "approval", "critical_value",
            "activity_status", "bl_start", "bl_finish"}


def _f(v):
    return float(v) if isinstance(v, Decimal) else v


def _d(v):
    return v.isoformat() if v else None


def _var(a, b):
    return (a - b).days if a and b else None


def act_dict(a, case=None):
    ch = a.checked()
    out = {"id": a.pk, "project_id": a.project_id, "schedule": a.schedule, "activity_id": a.activity_id, "name": a.name, "is_new": a.is_new, "missing": a.missing,
           "in_master": a.in_master, "approval": a.approval, "pending": a.pending or {}, "return_note": a.return_note,
           "start_actual": a.start_actual, "finish_actual": a.finish_actual, "activity_status": a.activity_status,
           "wbs_major": a.wbs_major, "wbs_sub": a.wbs_sub,
           "critical_value": a.critical_value, "critical": a.critical, "v4w": float(a.v4w), "v4m": float(a.v4m), "in_4w": a.in_4w, "in_4m": a.in_4m,
           "bl_budget": _f(a.bl_budget), "bl_start": _d(a.bl_start), "bl_finish": _d(a.bl_finish), "bl_critical_value": a.bl_critical_value,
           "start_var": _var(a.start, a.bl_start), "finish_var": _var(a.finish, a.bl_finish),
           "checked": [{"key": k, "label": CLABEL[k], "party": COWNER[k], "date": _d(getattr(a, f"d_{k}")), "remarks": getattr(a, f"r_{k}")} for k in ch],
           "party": svc.party_of(ch, a.action_by), "due": _d(svc.due_of(a, ch)), "data_issue": svc.data_issue(a.status, ch),
           "readiness_source": svc.version_label(a.readiness_version) if a.readiness_version_id else None,
           "no_issue_confirmation": a.no_issue_confirmation, "ni_state": a.ni_state if a.status == "No Issue" else None,
           "ni_confirmed_by": a.ni_confirmed_by.full_name if a.ni_state in ("confirmed", "not_confirmed") and a.ni_confirmed_by_id else None,
           "ni_confirmed_at": a.ni_confirmed_at if a.ni_state in ("confirmed", "not_confirmed") else None, "ni_auto": a.ni_auto,
           "ni_due": a.ni_due if a.ni_state == "pending" else None, "ni_requested_at": a.ni_requested_at, "ni_note": a.ni_note, "ni_review_note": a.ni_review_note}
    for k in IMPORTED_FIELDS:
        out[k] = _d(getattr(a, k)) if IMPORTED_FIELDS[k][2] == "date" else _f(getattr(a, k))
    for k, (_, _, t) in MANUAL_FIELDS.items():
        out[k] = _d(getattr(a, k)) if t == "date" else getattr(a, k)
    out["case"] = {"id": case.pk, "number": case.number, "step": case.step} if case else None
    return out


def _case_map(project, ids=None):
    m = {}
    qs = AcceptanceCase.activities.through.objects.filter(**scope(project, "acceptancecase__project")).select_related("acceptancecase").order_by("acceptancecase__created_at")
    if ids is not None:
        qs = qs.filter(activity_id__in=ids)
    for row in qs:
        m[row.activity_id] = row.acceptancecase
    return m


def _ticked_q():
    q = Q()
    for k in CKEYS:
        q |= Q(**{f"c_{k}": True})
    return q


def _no_date_q():
    """A ticked constraint without its action date."""
    q = Q()
    for k in CKEYS:
        q |= Q(**{f"c_{k}": True, f"d_{k}__isnull": True})
    return q


def _issue_q():
    """Readiness No Issue while a constraint is ticked."""
    return Q(status="No Issue") & _ticked_q()


def _needs_input_q():
    return (Q(in_4m=True, status="") | Q(in_4w=True, status="") | Q(status__in=("Controlled", "Uncontrolled")) & ~_ticked_q() | _no_date_q())


def filtered_activities(project, params):
    from apps.core.models import SystemSetting
    qs = shown(project, Activity).select_related("readiness_version", "ni_confirmed_by")
    if params.get("schedule") in ("int", "ext"):
        qs = qs.filter(schedule=params["schedule"])
    if params.get("master") == "1":
        qs = qs.filter(in_master=True)
    q = (params.get("q") or "").strip()
    if q:
        rq = Q()
        for k in CKEYS:     # each constraint's own remarks
            rq |= Q(**{f"r_{k}__icontains": q})
        qs = qs.filter(Q(activity_id__icontains=q) | Q(name__icontains=q) | rq)
    for k in ("wbs_major", "wbs_sub"):
        v = params.get(k)
        if v:
            qs = qs.filter(**{f"{k}__iexact": "" if v == "(blank)" else v})
    for k in ("status", "action_by", "approval", "activity_status"):
        v = params.get(k)
        if v:
            qs = qs.filter(**{k: ""}) if v == "(blank)" else qs.filter(**{k: v})
    conf = params.get("confirmation")     # No Issue classification
    if conf in ("confirmed", "not_confirmed", "pending"):
        qs = qs.filter(status="No Issue", ni_state=conf)
    elif conf == "not_requested":
        qs = qs.filter(status="No Issue", ni_state="")
    elif conf == "auto":
        qs = qs.filter(status="No Issue", ni_state="confirmed", ni_auto=True)
    elif conf == "open":            # not Confirmed yet
        qs = qs.filter(status="No Issue").exclude(ni_state="confirmed")
    col = params.get("column")
    if col in CKEYS:
        qs = qs.filter(**{f"c_{col}": True})
    elif col == "none":
        qs = qs.exclude(_ticked_q())
    win = params.get("window")
    if win in HORIZONS:
        qs = qs.filter(**{svc.IN[win]: True})
    flag = params.get("flag")
    if flag == "need":
        qs = qs.filter(_needs_input_q())
    elif flag == "issue":
        qs = qs.filter(_issue_q())
    elif flag == "nodate":
        qs = qs.filter(_no_date_q())
    elif flag == "noesc":
        qs = qs.filter(status="Uncontrolled", cases__isnull=True)
    elif flag == "new":
        qs = qs.filter(is_new=True)
    elif flag == "missing":
        qs = qs.filter(missing=True)
    elif flag == "notmaster":
        qs = qs.filter(in_master=False)
    elif flag == "pending":
        qs = qs.exclude(approval="approved")
    elif flag == "critical":
        qs = qs.filter(critical=True)
    elif flag == "started":
        qs = qs.filter(activity_status="In Progress")
    elif flag == "slipped":
        qs = qs.filter(finish__gt=F("bl_finish"))
    crit = params.get("critical")
    lim, near = SystemSetting.get().critical_limit, SystemSetting.get().near_critical_days
    if crit == "1":
        qs = qs.filter(critical=True)
    elif crit == "near":
        qs = qs.filter(critical_value__gt=lim, critical_value__lte=lim + near)
    elif crit == "neg":
        qs = qs.filter(critical_value__lt=0)
    o = params.get("ordering") or "activity_id"
    if o.lstrip("-") in SORTABLE:
        qs = qs.order_by(o, "activity_id")
    return qs


@api_view(["GET"])
@cached("role")
def activities(request, project_id):
    project, role = project_and_role(request, project_id)
    qs = filtered_activities(project, request.query_params)
    pager = StandardPagination()
    page = pager.paginate_queryset(qs, request)
    cm = _case_map(project, [a.pk for a in page])
    resp = pager.get_paginated_response([act_dict(a, cm.get(a.pk)) for a in page])
    agg = qs.aggregate(v4w=Sum("v4w"), v4m=Sum("v4m"), budget=Sum("budget"))
    resp.data["totals"] = {k: float(v or 0) for k, v in agg.items()}
    resp.data["role"] = role
    return resp


@api_view(["GET"])
def activity_gantt(request, project_id):
    """Gantt roll-up of the master schedule with the list's filters: per work category and work package, the earliest start,
    latest finish (and baseline), counts by status and critical. Activities of a package are read with the activities list."""
    project, role = project_and_role(request, project_id)
    params = request.query_params.copy()
    params["master"] = "1"
    qs = filtered_activities(project, params)
    rows = list(qs.values("wbs_major", "wbs_sub", "start", "finish", "bl_start", "bl_finish", "activity_status", "critical", "budget"))
    lm, ls = _wbs_labels(r["wbs_major"] for r in rows), _wbs_labels(r["wbs_sub"] for r in rows)

    def blank():
        return {"n": 0, "start": None, "finish": None, "bl_start": None, "bl_finish": None, "completed": 0, "in_progress": 0, "critical": 0, "budget": 0.0}

    def add(g, r):
        g["n"] += 1
        for k, fn in (("start", min), ("bl_start", min), ("finish", max), ("bl_finish", max)):
            v = r[k] or (r["finish"] if k == "start" else r["start"] if k == "finish" else None)
            if v:
                g[k] = v if g[k] is None else fn(g[k], v)
        g["completed"] += r["activity_status"] == "Completed"
        g["in_progress"] += r["activity_status"] == "In Progress"
        g["critical"] += bool(r["critical"]) and r["activity_status"] != "Completed"
        g["budget"] += float(r["budget"] or 0)

    cats, total = {}, blank()
    for r in rows:
        km, ks = (r["wbs_major"] or "").strip().upper(), (r["wbs_sub"] or "").strip().upper()
        c = cats.setdefault(km, {**blank(), "name": lm[km], "key": r["wbs_major"] or "(blank)", "packages": {}})
        pk = c["packages"].setdefault(ks, {**blank(), "name": ls[ks], "key": r["wbs_sub"] or "(blank)"})
        for g in (total, c, pk):
            add(g, r)

    def out(g):
        return {**{k: (_d(v) if k in ("start", "finish", "bl_start", "bl_finish") else v) for k, v in g.items() if k != "packages"},
                **({"packages": sorted((out(x) for x in g["packages"].values()), key=lambda x: (x["start"] or "9", x["name"]))} if "packages" in g else {})}
    groups = sorted((out(c) for c in cats.values()), key=lambda x: (x["start"] or "9", x["name"]))
    return Response({"total": out(total), "groups": groups, "today": _d(date.today())})


@api_view(["GET"])
@cached("role")
def activity_stats(request, project_id):
    project, role = project_and_role(request, project_id)
    qs = shown(project, Activity)
    p = request.query_params
    if p.get("schedule") in ("int", "ext"):
        qs = qs.filter(schedule=p["schedule"])
    if p.get("master") == "1":
        qs = qs.filter(in_master=True)
    if p.get("window") in HORIZONS:
        qs = qs.filter(**{svc.IN[p["window"]]: True})
    agg = qs.aggregate(n=Count("id"), v4w=Sum("v4w"), v4m=Sum("v4m"), budget=Sum("budget"), bl=Sum("bl_budget"))
    by = {r["status"] or "Not set": float(r["v"] or 0) for r in qs.filter(in_4m=True).values("status").annotate(v=Sum("v4m"))}
    appr = {r["approval"]: r["n"] for r in qs.values("approval").annotate(n=Count("id"))}
    ast = {r["activity_status"] or "Not set": r["n"] for r in qs.values("activity_status").annotate(n=Count("id"))}
    base = None if getattr(project, "is_portfolio", False) else project.plan_versions.filter(sched_q(project), kind="ms", is_baseline=True).order_by("-schedule").first()
    return Response({"count": agg["n"], "v4w": float(agg["v4w"] or 0), "v4m": float(agg["v4m"] or 0), "budget": float(agg["budget"] or 0),
                     "bl_budget": float(agg["bl"] or 0), "by_activity_status": ast, "critical": qs.filter(critical=True).count(),
                     "critical_open": qs.filter(critical=True).exclude(activity_status="Completed").count(),
                     "slipped": qs.filter(finish__gt=F("bl_finish")).exclude(activity_status="Completed").count(),
                     "baseline": svc.version_dict(base) if base else None,
                     "by_status_4m": by, "approval": appr, "needs_input": qs.filter(_needs_input_q()).count(), "no_date": qs.filter(_no_date_q()).count(),
                     "data_issues": qs.filter(_issue_q()).count(),
                     "no_issue": _ni_counts(qs),
                     "not_escalated": qs.filter(status="Uncontrolled", cases__isnull=True, in_4m=True).count(),
                     "in_4w": qs.filter(in_4w=True).count(), "in_4m": qs.filter(in_4m=True).count(),
                     "columns": [{"key": k, "label": l, "party": o, "n": qs.filter(**{f"c_{k}": True}).count()} for k, l, o in CONSTRAINT_COLUMNS],
                     "locked": project.import_locked, "locked_by": project.locked_by.full_name if project.locked_by else None,
                     "locked_at": project.locked_at, "file": project.lookahead_file, "role": role,
                     "schedules": shown_schedules(project), "by_schedule": {r["schedule"]: r["n"] for r in qs.values("schedule").annotate(n=Count("id"))}})


def _ni_counts(qs):
    """No Issue activities by classification."""
    c = qs.filter(status="No Issue").aggregate(n=Count("id"), ok=Count("id", filter=Q(ni_state="confirmed")), nc=Count("id", filter=Q(ni_state="not_confirmed")),
                                                pe=Count("id", filter=Q(ni_state="pending")), auto=Count("id", filter=Q(ni_state="confirmed", ni_auto=True)))
    return {"total": c["n"], "confirmed": c["ok"], "not_confirmed": c["nc"], "pending": c["pe"], "auto": c["auto"],
            "not_requested": c["n"] - c["ok"] - c["nc"] - c["pe"], "share": round(c["ok"] / c["n"], 4) if c["n"] else None}


@api_view(["GET", "PATCH"])
def activity_detail(request, project_id, pk):
    project, role = project_and_role(request, project_id)
    a = get_object_or_404(Activity, **scope(project), pk=pk)
    if request.method == "PATCH":
        svc.draft(a, request.data.get("changes", {}), request.user, role, can_add_lookup_value(request.user, role))
        if request.data.get("submit"):
            try:
                svc.submit(project, [a], request.user, role)
            except ValidationError as e:  # keep the draft, explain why it was not submitted
                msg = e.detail[0] if isinstance(e.detail, list) else e.detail
                return Response({"detail": f"Draft saved but not submitted. {msg}", "draft_saved": True}, status=400)
            a.refresh_from_db()
    case = _case_map(project, [a.pk]).get(a.pk)
    eff = svc._effective(a)
    warnings = [m for f, lvl, m in dr.check_record("la", eff) if lvl == "warning"]
    lines = [{"version": svc.version_dict(l.version), "status": l.status, "flags": [CLABEL[k] for k in l.flags], "start": _d(l.start), "finish": _d(l.finish),
              "critical_value": l.critical_value, "budget": float(l.budget), "activity_status": l.activity_status}
             for l in a.plan_lines.select_related("version", "version__imported_by").filter(version__superseded=False).order_by("-version__period", "version__kind")[:60]]
    return Response({**act_dict(a, case), "history": history("activity", a.pk), "role": role, "perms": sorted(R.perms(role)), "warnings": warnings, "plans": lines})


# ---------------------------------------------------------------- critical path
NO_WBS = "Not assigned"


def _wbs_labels(values):
    """Group WBS names case-insensitively (“ENGINEERING” / “Engineering”); the label is the most frequent spelling."""
    seen = {}
    for v in values:
        k = (v or "").strip().upper()
        seen.setdefault(k, {}).setdefault((v or "").strip(), 0)
        seen[k][(v or "").strip()] += 1
    return {k: (max(c.items(), key=lambda x: x[1])[0] if k else NO_WBS) for k, c in seen.items()}


def _cp_rows(project, scope_):
    """Rows of the critical path scope. “all”: the master schedule; “4w” / “4m”: the current look-ahead version of each
    project, with that plan's own Critical, dates and activity status (readiness and constraints from the activity)."""
    cols = ["id", "schedule", "activity_id", "name", "wbs_major", "wbs_sub", "critical_value", "activity_status", "status", "budget", "start", "finish",
            "start_actual", "bl_start", "bl_finish", "in_4w", "in_4m", "project__code"] + [f"c_{k}" for k in CKEYS]
    if scope_ == "all":
        return list(shown(project, Activity).filter(in_master=True).values(*cols)), None, []
    from apps.core.models import Project
    projects = [project] if not getattr(project, "is_portfolio", False) else list(Project.objects.filter(pk__in=project.ids))
    vs = []
    for pr in projects:
        for sch in shown_schedules(pr):
            v = pr.plan_versions.filter(schedule=sch, kind=scope_, superseded=False).order_by("-period").first()
            if v:
                vs.append(v)
    rows = []
    for v in vs:
        acts = {a["activity_id"]: a for a in Activity.objects.filter(project=v.project, schedule=v.schedule).values(*cols)}
        for l in v.lines.all():
            a = acts.get(l.activity_id) or {}
            rows.append({**{c: a.get(c) for c in cols}, "schedule": v.schedule, "in_4w": scope_ == "4w" or bool(a.get("in_4w")), "in_4m": scope_ == "4m" or bool(a.get("in_4m")), "id": a.get("id"), "activity_id": l.activity_id, "name": l.name, "project__code": v.project.code,
                         "status": a.get("status") or "", "wbs_major": l.wbs_major or a.get("wbs_major") or "", "wbs_sub": l.wbs_sub or a.get("wbs_sub") or "",
                         "critical_value": l.critical_value, "activity_status": l.activity_status, "budget": l.budget,
                         "start": l.start, "finish": l.finish, "start_actual": l.start_actual})
    return rows, (vs[0] if len(vs) == 1 else None), vs


@api_view(["GET"])
@cached("role")
def critical_path(request, project_id):
    from apps.core.models import SystemSetting
    project, role = project_and_role(request, project_id)
    st = SystemSetting.get()
    lim, near = st.critical_limit, st.near_critical_days
    sc = request.query_params.get("scope") if request.query_params.get("scope") in ("4w", "4m") else "all"
    rows, ver, vers = _cp_rows(project, sc)
    is_crit = lambda r: r["critical_value"] is not None and r["critical_value"] <= lim
    is_near = lambda r: r["critical_value"] is not None and lim < r["critical_value"] <= lim + near
    crit = [r for r in rows if is_crit(r)]
    open_ = sorted((r for r in crit if r["activity_status"] != "Completed"), key=lambda r: (r["start"] or r["finish"] or date.max, r["finish"] or date.max, r["activity_id"]))
    lab_major = _wbs_labels(r["wbs_major"] for r in rows)
    lab_sub = _wbs_labels(r["wbs_sub"] for r in rows)
    cats = {}
    for r in rows:
        km, ks = (r["wbs_major"] or "").strip().upper(), (r["wbs_sub"] or "").strip().upper()
        c = cats.setdefault(km, {"name": lab_major[km], "activities": 0, "critical": 0, "near": 0, "in_progress": 0, "uncontrolled": 0, "controlled": 0,
                                 "no_issue": 0, "budget": 0.0, "packages": {}})
        pk = c["packages"].setdefault(ks, {"name": lab_sub[ks], "activities": 0, "critical": 0, "near": 0, "uncontrolled": 0, "controlled": 0, "budget": 0.0})
        for x in (c, pk):
            x["activities"] += 1
        if is_near(r):
            c["near"] += 1
            pk["near"] += 1
        if is_crit(r) and r["activity_status"] != "Completed":
            for x in (c, pk):
                x["critical"] += 1
                x["budget"] += float(r["budget"] or 0)
                x["uncontrolled"] += r["status"] == "Uncontrolled"
                x["controlled"] += r["status"] == "Controlled"
            c["no_issue"] += r["status"] == "No Issue"
            c["in_progress"] += r["activity_status"] == "In Progress"
    categories = sorted(cats.values(), key=lambda c: (-c["critical"], -c["near"], c["name"]))
    for c in categories:
        c["packages"] = sorted(c["packages"].values(), key=lambda x: (-x["critical"], -x["near"], x["name"]))
    months = {}
    for r in open_:
        d0 = r["start"] or r["finish"]
        k = d0.replace(day=1).isoformat() if d0 else "none"
        m = months.setdefault(k, {"month": k, "n": 0, "budget": 0.0, "uncontrolled": 0, "controlled": 0, "no_issue": 0})
        m["n"] += 1
        m["budget"] += float(r["budget"] or 0)
        m["uncontrolled"] += r["status"] == "Uncontrolled"
        m["controlled"] += r["status"] == "Controlled"
        m["no_issue"] += r["status"] == "No Issue"
    last = max((r for r in rows if r["finish"]), key=lambda r: r["finish"], default=None)
    # critical activities to complete in each scope, for the scope switch
    scopes = {}
    for k in ("all", "4w", "4m"):
        rr = rows if k == sc else _cp_rows(project, k)[0]
        scopes[k] = {"activities": len(rr), "critical_open": sum(1 for r in rr if is_crit(r) and r["activity_status"] != "Completed")}
    st_count = lambda v: sum(1 for r in open_ if (r["status"] or "") == v)
    return Response({
        "scope": sc, "scopes": scopes, "limit": lim, "near_days": near, "role": role,
        "version": {"id": ver.pk, "label": svc.version_label(ver), "period_label": svc.version_dict(ver)["period_label"], "data_date": _d(ver.data_date)} if ver else None,
        "counts": {"activities": len(rows), "with_value": sum(1 for r in rows if r["critical_value"] is not None), "critical": len(crit), "critical_open": len(open_),
                   "critical_completed": len(crit) - len(open_), "in_progress": sum(1 for r in open_ if r["activity_status"] == "In Progress"),
                   "near": sum(1 for r in rows if is_near(r) and r["activity_status"] != "Completed"),
                   "negative": sum(1 for r in open_ if r["critical_value"] < 0),
                   "uncontrolled": st_count("Uncontrolled"), "controlled": st_count("Controlled"), "no_issue": st_count("No Issue"), "not_set": st_count(""),
                   "budget": sum(float(r["budget"] or 0) for r in open_),
                   "slipped": sum(1 for r in open_ if r["finish"] and r["bl_finish"] and r["finish"] > r["bl_finish"])},
        "categories": categories,
        "months": [months[k] for k in sorted(months)],
        "project_finish": {"activity_id": last["activity_id"], "name": last["name"], "finish": _d(last["finish"]), "bl_finish": _d(last["bl_finish"]),
                           "variance": _var(last["finish"], last["bl_finish"])} if last else None,
        "versions": [svc.version_dict(x) for x in vers], "schedules": shown_schedules(project),
        "path": [{"id": r["id"], "project": r["project__code"], "schedule": r["schedule"], "activity_id": r["activity_id"], "name": r["name"],
                  "category": lab_major[(r["wbs_major"] or "").strip().upper()], "package": lab_sub[(r["wbs_sub"] or "").strip().upper()],
                  "start": _d(r["start"]), "finish": _d(r["finish"]), "start_actual": r["start_actual"], "finish_var": _var(r["finish"], r["bl_finish"]),
                  "bl_start": _d(r.get("bl_start")), "bl_finish": _d(r.get("bl_finish")),
                  "critical_value": r["critical_value"], "activity_status": r["activity_status"], "status": r["status"] or "", "budget": float(r["budget"] or 0),
                  "in_4w": r["in_4w"], "in_4m": r["in_4m"], "checked": [CLABEL[k] for k in CKEYS if r.get(f"c_{k}")]} for r in open_[:2000]],
        "truncated": len(open_) > 2000,
    })


# ---------------------------------------------------------------- plan versions
@api_view(["GET"])
@cached("role")
def versions(request, project_id):
    project, role = project_and_role(request, project_id)
    require(not getattr(project, "is_portfolio", False), "Open a single project to see its plan versions.")
    kind = request.query_params.get("kind")
    pv = project.plan_versions.filter(sched_q(project))
    qs = pv.select_related("imported_by")
    if kind:
        qs = qs.filter(kind=kind)
    if request.query_params.get("schedule") in ("int", "ext"):
        qs = qs.filter(schedule=request.query_params["schedule"])
    by_kind = {k: pv.filter(kind=k).count() for k, _ in PlanVersion.KINDS}
    return Response({"results": [svc.version_dict(v) for v in qs], "by_kind": by_kind, "role": role, "schedules": shown_schedules(project),
                     "current": {k: (lambda v: svc.version_dict(v) if v else None)(pv.filter(kind=k, superseded=False).order_by("-schedule", "-period").first())
                                 for k, _ in PlanVersion.KINDS}})


@api_view(["GET", "PATCH"])
def version_detail(request, project_id, vid):
    project, role = project_and_role(request, project_id)
    v = get_object_or_404(PlanVersion.objects.filter(sched_q(project)), project=project, pk=vid)
    if request.method == "PATCH":
        require(can(role, "edit_version_note"), "Your role does not edit version notes.")
        v.note = str(request.data.get("note", ""))[:500]
        v.save(update_fields=["note"])
    qs = v.lines.all()
    p = request.query_params
    q = (p.get("q") or "").strip()
    if q:
        qs = qs.filter(Q(activity_id__icontains=q) | Q(name__icontains=q))
    if p.get("status"):
        qs = qs.filter(status="" if p["status"] == "(blank)" else p["status"])
    for k in ("wbs_major", "wbs_sub"):
        if p.get(k):
            qs = qs.filter(**{f"{k}__iexact": p[k]})
    if p.get("column") in CKEYS:
        qs = qs.filter(flags__contains=[p["column"]])
    pager = StandardPagination()
    page = pager.paginate_queryset(qs, request)
    resp = pager.get_paginated_response([{"activity_id": l.activity_id, "name": l.name, "budget": float(l.budget), "start": _d(l.start), "finish": _d(l.finish),
                                          "start_actual": l.start_actual, "finish_actual": l.finish_actual, "critical_value": l.critical_value, "wbs_major": l.wbs_major, "wbs_sub": l.wbs_sub,
                                          "activity_status": l.activity_status, "status": l.status, "flags": [CLABEL[k] for k in l.flags],
                                          "constraints": [{"key": k, "label": CLABEL[k], "remarks": svc._crem(l, k), "date": _d(svc._cdate(l, k))} for k in l.flags],
                                          } for l in page])
    resp.data["version"] = svc.version_dict(v)
    resp.data["role"] = role
    return resp


@api_view(["POST"])
def version_baseline(request, project_id, vid):
    project, role = project_and_role(request, project_id)
    v = get_object_or_404(PlanVersion, project=project, pk=vid)
    svc.set_baseline(project, v, request.user, role)
    return Response(svc.version_dict(v))


@api_view(["GET"])
def version_compare(request, project_id):
    project, role = project_and_role(request, project_id)
    p = request.query_params
    a = get_object_or_404(PlanVersion, project=project, pk=p.get("a"))
    b = get_object_or_404(PlanVersion, project=project, pk=p.get("b"))
    if a.kind != b.kind and "ms" in (a.kind, b.kind):
        raise ValidationError("Compare two look-ahead versions, or two master schedule versions.")
    return Response(svc.compare(a, b))


@api_view(["POST"])
def activity_action(request, project_id, pk, action):
    project, role = project_and_role(request, project_id)
    a = get_object_or_404(Activity, **scope(project), pk=pk)
    if action == "discard":
        svc.discard(project, a, request.user, role)
    elif action == "pd-update":
        svc.pd_update(project, a, request.data.get("changes", {}), request.data.get("note", ""), request.user, role)
    elif action == "submit":
        svc.submit(project, [a], request.user, role)
    elif action == "approve":
        svc.approve(project, [a], request.user, role)
    elif action == "return":
        svc.return_to_pcm(project, [a], request.user, role, request.data.get("note", ""))
    elif action in ("confirm", "classify"):
        if a.status != "No Issue":
            raise ValidationError("Only an activity whose readiness is No Issue can be classified.")
        d = request.data
        n, _ = ni.classify(project, [a], d.get("decision", "confirmed"), d.get("note", ""), request.user, role)
        if not n:
            raise ValidationError("This activity is already classified.")
    elif action == "review":
        _single(project)
        n, _, _ = ni.review(project, [a], request.data.get("decision"), request.data, request.user, role)
        if not n:
            raise ValidationError("Only a Not Confirmed activity can be reviewed.")
    else:
        raise ValidationError("Unknown action")
    a.refresh_from_db()
    return Response({**act_dict(a, _case_map(project, [a.pk]).get(a.pk)), "history": history("activity", a.pk), "role": role, "perms": sorted(R.perms(role))})


@api_view(["POST"])
def activities_bulk(request, project_id):
    """Bulk actions on selected ids, or on everything matching the current filters (all_matching=true)."""
    project, role = project_and_role(request, project_id)
    d = request.data
    if d.get("all_matching"):
        acts = list(filtered_activities(project, d.get("filters") or {}))
    else:
        acts = list(project.activities.filter(pk__in=d.get("ids") or []))
    action = d.get("action")
    if action == "set":
        require(can(role, "draft_readiness"), "Your role does not draft readiness changes.")
        field = d.get("field")
        if field not in MANUAL_FIELDS:
            raise ValidationError("Unknown field")
        for a in acts:
            svc.draft(a, {field: d.get("value", "")}, request.user, role, can_add_lookup_value(request.user, role))
        n = len(acts)
    elif action == "submit":
        n = svc.submit(project, acts, request.user, role)
    elif action == "approve":
        n = svc.approve(project, acts, request.user, role)
    elif action == "return":
        n = svc.return_to_pcm(project, acts, request.user, role, d.get("note", ""))
    elif action in ("confirm", "classify"):
        n, skipped = ni.classify(project, acts, d.get("decision", "confirmed"), d.get("note", ""), request.user, role)
        return Response({"affected": n, "skipped": skipped})
    elif action == "review":
        _single(project)
        n, skipped, stats = ni.review(project, acts, d.get("decision"), d, request.user, role)
        return Response({"affected": n, "skipped": skipped, "sync": stats})
    else:
        raise ValidationError("Unknown action")
    return Response({"affected": n})


@api_view(["GET", "POST"])
def no_issue(request, project_id, action=None):
    """No Issue classification page: GET the summary; POST request (PCM) / confirm-lookahead (PD)."""
    project, role = project_and_role(request, project_id)
    if request.method == "POST":
        _single(project)
        if action == "request":
            ni.request_confirmation(project, request.user, role, request.data.get("note", ""))
        elif action == "confirm-lookahead":
            ni.confirm_lookahead(project, request.user, role, request.data.get("note", ""))
        else:
            raise ValidationError("Unknown action")
    return Response(ni.summary(project, role))


@api_view(["GET"])
@cached("role")
def summary(request, project_id):
    project, role = project_and_role(request, project_id)
    p = request.query_params
    w1 = to_date(p.get("week1")) if p.get("week1") else None
    return Response(svc.summarize(project, p.get("horizon", "v4m"), p.get("preview") == "1", w1, p.get("version") or None))


def case_dict(c, full=False):
    out = {"id": c.pk, "number": c.number, "schedule": c.schedule, "party": c.party, "horizon": c.horizon, "horizon_label": HORIZONS[c.horizon],
           "value": float(c.value), "savings": float(c.savings), "value_to_accept": float(c.value_to_accept), "risk": c.risk,
           "step": c.step, "cr_from": c.cr_from, "earliest_due": _d(c.earliest_due), "created_at": c.created_at, "step_since": c.step_since,
           "closed_at": c.closed_at, "label": svc.case_label(c), "activities_count": c.activities.count(),
           "project": {"id": c.project_id, "code": c.project.code, "name": c.project.name}}
    if full:
        out["events"] = [{"at": e.created_at, "user": e.user.full_name if e.user else "", "role": e.role, "step": e.step, "action": e.action,
                          "note": e.note, "target": _f(e.target), "saving": _f(e.saving), "risk": e.risk} for e in c.events.select_related("user")]
        out["activities"] = [{"id": a.pk, "activity_id": a.activity_id, "name": a.name, "value": float(getattr(a, c.horizon)),
                              "conclusion": ", ".join(CLABEL[k] for k in a.checked()), "action_date": _d(svc.due_of(a, a.checked())),
                              "constraint": "; ".join(getattr(a, f"r_{k}") for k in a.checked() if getattr(a, f"r_{k}")), "status": a.status}
                             for a in c.activities.all().order_by("-" + c.horizon)]
    return out


@api_view(["GET", "POST"])
def cases(request, project_id):
    project, role = project_and_role(request, project_id)
    if request.method == "POST":
        made = svc.create_cases(project, request.data.get("horizon", "v4m"), request.user, role)
        return Response({"created": len(made), "cases": [case_dict(c) for c in made]})
    qs = project.cases.filter(sched_q(project)).select_related("project").prefetch_related("events")
    step = request.query_params.get("step")
    if step:
        qs = qs.filter(step=step)
    pager = StandardPagination()
    page = pager.paginate_queryset(qs, request)
    return pager.get_paginated_response([case_dict(c) for c in page])


@api_view(["GET"])
def not_escalated(request, project_id):
    project, role = project_and_role(request, project_id)
    hz = request.query_params.get("horizon", "v4m")
    rows = svc.not_escalated(project, hz)
    groups = {}
    for a in rows:
        pty = svc.party_of(a.checked(), a.action_by)
        g = groups.setdefault(pty, {"party": pty, "value": 0.0, "count": 0})
        g["value"] += float(getattr(a, hz))
        g["count"] += 1
    by_step = {r["step"]: r["n"] for r in project.cases.filter(sched_q(project)).values("step").annotate(n=Count("id"))}
    return Response({"horizon": hz, "count": len(rows), "value": sum(g["value"] for g in groups.values()),
                     "parties": sorted(groups.values(), key=lambda g: -g["value"]), "by_step": by_step, "role": role})


@api_view(["GET"])
def case_detail(request, project_id, cid):
    project, role = project_and_role(request, project_id)
    c = get_object_or_404(AcceptanceCase, **scope(project), pk=cid)
    return Response({**case_dict(c, True), "role": role, "can_decide": can(role, STEP_PERM.get(c.step, "-")), "can_respond": c.step == "cr" and can(role, "submit_cases")})


@api_view(["POST"])
def case_decide(request, project_id, cid):
    project, role = project_and_role(request, project_id)
    c = get_object_or_404(AcceptanceCase, **scope(project), pk=cid)
    d = request.data
    svc.decide(c, request.user, role, d.get("action"), d.get("note", ""), d.get("target"), d.get("risk"), d.get("saving"))
    c.refresh_from_db()
    return Response({**case_dict(c, True), "role": role, "can_decide": can(role, STEP_PERM.get(c.step, "-")), "can_respond": c.step == "cr" and can(role, "submit_cases")})
