from decimal import Decimal
import datetime as dt
import os

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Count, F, Q, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view, parser_classes
from apps.core.perf import cached
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from apps.accounts.models import ProjectMembership, User
from apps.lookahead import services as la
from apps.lookahead.models import ACTIVITY_STATUSES, CONSTRAINT_COLUMNS, HORIZONS, IMPORTED_FIELDS, MANUAL_FIELDS, AcceptanceCase, Activity

from . import lookups as lk
from apps.accounts import roles as R

from . import departments as departments_mod
from apps.accounts.roles import ESCALATION
from .access import (constraint_q, department_of, sched_q, shown, shown_schedules, ROLE_LABELS, STEP_PERM, can, accessible_projects, scoped_projects, can_import_lookahead, can_import_plan,
                     is_portfolio, project_and_role, require, require_admin, role_on, scope)
from django.core.exceptions import ValidationError as DjangoValidationError

from apps.accounts import security

from . import datarules
from .currency import CURRENCIES, money_m
from .excel import open_workbook, to_date, to_dec
from .models import MONEY_SCALES, SCHEDULE_VIEWS, EmailSetting, ImportBatch, LookupList, LookupValue, Notification, Project, SystemSetting
from .pagination import StandardPagination
from .services import audit, notify, team_with


# ---------------------------------------------------------------- meta (everything the UI needs to render forms)
def settings_dict(s):
    return {"weeks_4w": s.weeks_4w, "weeks_4m": s.weeks_4m, "risk_medium": float(s.risk_medium),
            "risk_high": float(s.risk_high), "risk_critical": float(s.risk_critical), "allow_team_add_values": s.allow_team_add_values,
            "due_soon_days": s.due_soon_days, "case_stale_days": s.case_stale_days, "updated_at": s.updated_at,
            "currency": s.currency, "usd_rate": float(s.usd_rate), "currencies": CURRENCIES, "money_scale": s.money_scale,
            "clearance_buffer_days": s.clearance_buffer_days, "near_critical_days": s.near_critical_days, "critical_limit": s.critical_limit,
            "week_start_day": s.week_start_day, "same_date_precedence": s.same_date_precedence, "register_scope": s.register_scope,
            "require_action_dates": s.require_action_dates, "block_no_issue_constraints": s.block_no_issue_constraints,
            "lock_master_after_import": s.lock_master_after_import,
            "la_require_remarks_action_date": s.la_require_remarks_action_date, "la_4m_data_date_check": s.la_4m_data_date_check, "crr_target": s.crr_target,
            "import_skip_hidden_sheets": s.import_skip_hidden_sheets, "import_skip_hidden_columns": s.import_skip_hidden_columns,
            "ni_confirm_hours": s.ni_confirm_hours, "ni_auto_confirm": s.ni_auto_confirm, "la_confirm_hours": s.la_confirm_hours,
            "not_ours_days": s.not_ours_days, "reminder_days": s.reminders, "overdue_escalation_days": s.overdue_escalation_days}


def _wbs_meta(projects):
    """Work categories (Major WBS) and their work packages (Sub-WBS) found in the imported files of the given projects,
    grouped case-insensitively."""
    from apps.lookahead.views import _wbs_labels
    pairs = list(Activity.objects.filter(project__in=projects).exclude(wbs_major="").values_list("wbs_major", "wbs_sub").distinct())
    lm, ls = _wbs_labels(p[0] for p in pairs), _wbs_labels(p[1] for p in pairs)
    out = {}
    for m, sb in pairs:
        out.setdefault(lm[m.strip().upper()], set()).add(ls[(sb or "").strip().upper()])
    return [{"name": k, "packages": sorted(v)} for k, v in sorted(out.items())]


@api_view(["GET"])
@cached("all")
def meta(request):
    lists = {}
    for l in LookupList.objects.prefetch_related("values"):
        lists[l.key] = {"label": l.label, "group": l.group, "locked": l.locked,
                        "values": [{"value": v.value, "description": v.description, "classification": v.classification}
                                   for v in l.values.all() if v.is_active]}
    return Response({
        "lookups": lists, "settings": settings_dict(SystemSetting.get()), "data_rules": datarules.all_rules(), "roles": {c: R.label(c) for c in R.codes(active_only=False)}, "project_roles": R.codes("project"),
        "global_roles": R.codes("global"), "department_roles": R.department_codes(), "departments": departments_mod.departments(), "permissions": R.matrix(), "horizons": HORIZONS,
        "fields": {"imported": {k: {"label": v[0], "type": v[2]} for k, v in IMPORTED_FIELDS.items()},
                   "manual": {k: {"label": v[0], "lookup": v[1], "type": v[2]} for k, v in MANUAL_FIELDS.items()}},
        "constraint_columns": [{"key": k, "label": l, "party": o} for k, l, o in CONSTRAINT_COLUMNS],
        "activity_statuses": ACTIVITY_STATUSES,
        "wbs": _wbs_meta(scoped_projects(request)),
        "today": timezone.localdate().isoformat(),
        "time_zone": settings.TIME_ZONE,             # dates in forms are "today" in this zone, as the server checks them
        "controls": _controls_meta(),
    })


def _controls_meta():
    from apps.controls.models import Constraint
    from apps.controls.services import AREAS, LIFECYCLE, NO_AREA, PRIORITIES, types_shown
    return {"statuses": dict(Constraint.STATUS), "sources": dict(Constraint.SOURCES), "escalation": dict(Constraint.ESCALATION),
            "priorities": PRIORITIES, "lifecycle": LIFECYCLE, "types": types_shown(), "areas": AREAS + [NO_AREA]}


# ---------------------------------------------------------------- projects & portfolio
def project_stats(p):
    acts = shown(p, Activity)
    agg = acts.aggregate(n=Count("id"), v4w=Sum("v4w"), v4m=Sum("v4m"))
    unc = acts.filter(status="Uncontrolled").aggregate(v=Sum("v4m"))["v"] or 0
    st = {r["status"] or "Not set": float(r["v"] or 0) for r in acts.filter(in_4m=True).values("status").annotate(v=Sum("v4m"))}
    return {
        "activities": agg["n"], "v4w": float(agg["v4w"] or 0), "v4m": float(agg["v4m"] or 0),
        "critical_acts": acts.filter(critical=True).exclude(activity_status="Completed").count(),
        "completed": acts.filter(activity_status="Completed").count(), "in_progress": acts.filter(activity_status="In Progress").count(),
        "slipped": acts.filter(finish__gt=F("bl_finish")).exclude(activity_status="Completed").count(),
        "uncontrolled_4m": float(unc), "status_4m": st,
        "awaiting_pd": acts.filter(approval="submitted").count(), "returned": acts.filter(approval="returned").count(),
        "cases_open": p.cases.filter(sched_q(p)).exclude(step="done").count(), "cases_done": p.cases.filter(sched_q(p)).filter(step="done").count(),
        "cu_4m": acts.filter(in_4m=True, status__in=("Controlled", "Uncontrolled")).count(),
        **_ni_stats(acts),
        "last_import": _last_import(p),
        **_control_stats(p),
    }


def _ni_stats(acts):
    c = acts.filter(status="No Issue").aggregate(n=Count("id"), ok=Count("id", filter=Q(ni_state="confirmed")))
    return {"no_issue": c["n"], "no_issue_confirmed": c["ok"]}


def _last_import(p):
    """The latest look-ahead or master schedule imported, for the project card."""
    v = p.plan_versions.filter(superseded=False).order_by("-imported_at").first()
    if not v:
        return None
    return {"kind": v.kind, "kind_label": {"4w": "4-week", "4m": "4-month", "ms": "Master schedule"}.get(v.kind, v.kind),
            "period": v.period.isoformat(), "data_date": v.data_date.isoformat() if v.data_date else None, "imported_at": v.imported_at.isoformat()}


def _control_stats(p):
    from apps.controls.models import OPEN_STATES
    t = timezone.localdate()
    opn = p.constraints.filter(constraint_q(p), status__in=OPEN_STATES)
    return {"c_open": opn.count(), "c_overdue": opn.filter(required_by__lt=t).count(), "c_critical": opn.filter(critical=True).count()}


def project_dict(p, user, stats=False):
    mem = list(p.memberships.select_related("user").filter(user__is_active=True))
    out = {"id": p.id, "code": p.code, "erp_no": p.erp_no, "name": p.name, "business_unit": p.business_unit, "client": p.client,
           "location": p.location, "is_active": p.is_active, "import_locked": p.import_locked, "locked_at": p.locked_at,
           "locked_by": p.locked_by.full_name if p.locked_by else None, "first_week": p.first_week, "lookahead_file": p.lookahead_file,
           "schedule_view": p.schedule_view, "schedule_view_label": dict(SCHEDULE_VIEWS)[p.schedule_view],
           "schedules": {x: p.plan_versions.filter(schedule=x).exists() for x in ("int", "ext")},
           "role": (r := role_on(user, p)), "perms": sorted(R.perms(r)) if r else [],
           "pd": [{"id": m.user_id, "name": m.user.full_name} for m in mem if m.role == "PD"],
           "pcm": [{"id": m.user_id, "name": m.user.full_name} for m in mem if m.role == "PCM"],
           "team_size": len(mem)}
    if stats:
        out["stats"] = project_stats(p)
    return out


@api_view(["GET", "POST"])
@cached("user")
def projects(request):
    if request.method == "POST":
        require_admin(request.user)
        d = request.data
        # the Project Director and the PCM are optional at creation — they can be assigned later from the team panel
        pd_id, pcm_id = d.get("pd_id") or None, d.get("pcm_id") or None
        if pd_id and pcm_id and str(pd_id) == str(pcm_id):
            raise ValidationError("The PCM must be a different person from the Project Director.")
        for uid in (pd_id, pcm_id):
            if uid and not User.objects.filter(pk=uid, is_active=True).exists():
                raise ValidationError("Choose an active user.")
        if not (d.get("code") or "").strip() or not (d.get("name") or "").strip():
            raise ValidationError("Enter the project code and name.")
        try:
            with transaction.atomic():
                p = Project.objects.create(code=(d.get("code") or "").upper().strip()[:12], name=d.get("name", "").strip(), erp_no=d.get("erp_no", ""),
                                           business_unit=d.get("business_unit") or "Infrastructure BU", client=d.get("client", ""), location=d.get("location", ""),
                                           schedule_view=d.get("schedule_view") if d.get("schedule_view") in dict(SCHEDULE_VIEWS) else "both")
                if pd_id:
                    ProjectMembership.objects.create(project=p, user_id=pd_id, role="PD")
                if pcm_id:
                    ProjectMembership.objects.create(project=p, user_id=pcm_id, role="PCM")
        except IntegrityError:
            raise ValidationError("That project code is already used.")
        audit(p, request.user, "ADMIN", "project", p.pk, "Project created")
        notify(User.objects.filter(pk__in=[x for x in (pd_id, pcm_id) if x]), f"You were added to {p.code}", p.name, "info", p, f"/p/{p.code}")
        return Response(project_dict(p, request.user), status=201)
    qs = Project.objects.all() if (request.user.is_admin and request.query_params.get("all")) else accessible_projects(request.user)
    stats = request.query_params.get("stats") == "1"
    return Response([project_dict(p, request.user, stats) for p in qs.select_related("locked_by")])


@api_view(["GET", "PATCH", "DELETE"])
def project_detail(request, project_id):
    p = get_object_or_404(Project, pk=project_id)
    if request.method == "GET":
        project_and_role(request, project_id)
        return Response(project_dict(p, request.user, True))
    require_admin(request.user)
    if request.method == "DELETE":
        n = {"activities": p.activities.count(), "constraints": p.constraints.count()}
        audit(None, request.user, "ADMIN", "project", p.pk, f"Project {p.code} deleted", note=f"{p.name} · " + ", ".join(f"{v} {k}" for k, v in n.items()))
        p.delete()
        return Response(status=204)
    changes = []
    for k in ("name", "erp_no", "business_unit", "client", "location"):
        if k in request.data and str(request.data[k] or "") != str(getattr(p, k) or ""):
            changes.append({"field": k, "from": getattr(p, k), "to": request.data[k]})
            setattr(p, k, request.data[k])
    if "is_active" in request.data and bool(request.data["is_active"]) != p.is_active:
        changes.append({"field": "is_active", "from": p.is_active, "to": bool(request.data["is_active"])})
        p.is_active = bool(request.data["is_active"])
    if changes:
        audit(p, request.user, "ADMIN", "project", p.pk, "Project updated", changes)
    if "schedule_view" in request.data:
        if request.data["schedule_view"] not in dict(SCHEDULE_VIEWS):
            raise ValidationError({"schedule_view": ["Choose Internal and External, Internal only or External only."]})
        if p.schedule_view != request.data["schedule_view"]:
            audit(p, request.user, "ADMIN", "project", p.pk, f"Schedules shown: {dict(SCHEDULE_VIEWS)[request.data['schedule_view']]}",
                  note=f"was {dict(SCHEDULE_VIEWS)[p.schedule_view]}")
            p.schedule_view = request.data["schedule_view"]
    p.save()
    return Response(project_dict(p, request.user))


@api_view(["POST"])
def project_unlock(request, project_id):
    p, role = project_and_role(request, project_id)
    require(can(role, "lock_imports") or request.user.is_admin, "Only the Project Director can unlock the import.")
    p.import_locked = False
    p.save(update_fields=["import_locked"])
    audit(p, request.user, role, "project", p.pk, "Look-ahead import unlocked for PCM")
    notify(team_with(p, "import_master"), f"{p.code}: look-ahead import unlocked", "You may import the look-ahead again.", "info", p, "/imports")
    return Response(project_dict(p, request.user))


@api_view(["GET", "POST"])
def project_team(request, project_id):
    p = get_object_or_404(Project, pk=project_id)
    if request.method == "POST":
        require_admin(request.user)
        user = get_object_or_404(User, pk=request.data.get("user_id"))
        role = request.data.get("role")
        if role not in R.codes("project"):
            raise ValidationError("Choose an active project role.")
        dept = _department(role, request.data.get("department"))
        moved = []
        with transaction.atomic():
            if role == "PD":
                for m in ProjectMembership.objects.filter(project=p, role="PD").exclude(user=user):
                    m.role = "PLAN"
                    m.save()
                    moved.append(m.user.full_name)
            ProjectMembership.objects.update_or_create(project=p, user=user, defaults={"role": role, "department": dept})
        audit(p, request.user, "ADMIN", "team", user.pk, f"Role set to {role}", note=f"Moved to Planner: {', '.join(moved)}" if moved else "")
        notify([user], f"You are now {ROLE_LABELS[role]} on {p.code}", p.name, "info", p, "/")
        return Response({"moved_to_viewer": moved})
    if not request.user.is_admin:
        project_and_role(request, project_id)
    mem = p.memberships.select_related("user").order_by("role", "user__full_name")
    order = {r: i for i, r in enumerate(R.codes("project", active_only=False))}
    return Response(sorted([{"user_id": m.user_id, "name": m.user.full_name, "email": m.user.email, "job_title": m.user.job_title, "role": m.role,
                             "role_label": R.label(m.role), "department": m.department, "active": m.user.is_active} for m in mem], key=lambda x: (order.get(x["role"], 999), x["name"])))


@api_view(["DELETE"])
def project_team_member(request, project_id, user_id):
    require_admin(request.user)
    m = ProjectMembership.objects.filter(project_id=project_id, user_id=user_id).select_related("project", "user").first()
    if m:
        audit(m.project, request.user, "ADMIN", "team", user_id, f"Removed from the team ({m.role})", note=m.user.full_name)
        m.delete()
    return Response(status=204)


# ---------------------------------------------------------------- imports
@api_view(["GET", "POST"])
@parser_classes([MultiPartParser, FormParser, JSONParser])
def imports(request, project_id):
    p, role = project_and_role(request, project_id)
    if request.method == "GET":
        return Response([{"id": b.id, "kind": b.kind, "file": b.file_name, "mode": b.mode, "rows": b.rows, "added": b.added, "updated": b.updated,
                          "schedule": ((b.details or {}).get("schedule") or "int") if b.kind in ("ms", "4w", "4m", "la") else "",
                          "missing": b.missing, "details": b.details, "by": b.imported_by.full_name if b.imported_by else "", "at": b.created_at}
                         for b in p.imports.select_related("imported_by")[:50]])
    require(not is_portfolio(p), "Choose a single project to import files.")
    f = request.FILES.get("file")
    if not f:
        raise ValidationError("Choose an Excel file.")
    if os.path.splitext(f.name)[1].lower() not in (".xlsx", ".xlsm"):
        raise ValidationError("Upload an .xlsx or .xlsm file.")
    kind = request.data.get("kind", "ms")
    mode = request.data.get("mode", "update")
    preview = str(request.data.get("preview", "")).lower() in ("1", "true")
    try:
        wb = open_workbook(f)
    except DjangoValidationError as e:
        raise ValidationError(" ".join(e.messages))
    except Exception:
        raise ValidationError("That file could not be read as Excel.")
    if kind in ("ms", "4w", "4m"):
        require(can_import_plan(role, p, kind, request.data.get("schedule") or "int"), "The master schedule import is locked — ask the Project Director to unlock it." if role == "PCM" else "Only the PD or PCM imports plans.")
        sch = request.data.get("schedule") or "int"
        if sch not in ("int", "ext"):
            raise ValidationError({"schedule": ["Choose the Internal or the External schedule."]})
        res = la.import_plan(p, request.user, role, wb, f.name, kind, request.data.get("period") or None,
                             str(request.data.get("baseline", "")).lower() in ("1", "true"), request.data.get("note", ""), preview, sch,
                             request.data.get("data_date") or None, sheet=request.data.get("sheet") or None)
    else:
        raise ValidationError("Unknown import kind")
    return Response({"preview": preview, **res})


# ---------------------------------------------------------------- users (admin)
def user_dict(u):
    return {"id": u.id, "email": u.email, "full_name": u.full_name, "job_title": u.job_title, "business_unit": u.business_unit,
            "global_role": u.global_role, "department": u.department, "is_active": u.is_active, "last_login": u.last_login, "email_notifications": u.email_notifications,
            "locked": bool(u.locked_until and u.locked_until > timezone.now()),
            "memberships": [{"project_id": m.project_id, "code": m.project.code, "role": m.role, "department": m.department} for m in u.memberships.all()]}


def _department(role, value):
    """The department of a department-bound role (Site Department, Focal Point, Head of Department); blank for other roles."""
    from . import departments as D
    if not R.department_scope(role):
        return ""
    v = D.normalize(str(value or ""))
    if v and v not in D.departments():
        raise ValidationError({"department": ["Choose an active department (Reference data → Departments)."]})
    return v


USER_SORTABLE = {"full_name", "email", "job_title", "last_login", "is_active", "global_role"}


def _clean_text(v, n):
    return str(v or "").strip()[:n]


def _valid_email(v):
    from django.core.validators import validate_email
    email = str(v or "").lower().strip()
    try:
        validate_email(email)
    except DjangoValidationError:
        raise ValidationError("Enter a valid e-mail address.")
    return email


def _set_password(u, pw):
    from django.contrib.auth import password_validation
    pw = str(pw or "")
    if not pw:
        raise ValidationError("Set an initial password (share it with the person securely; they can change it from My profile).")
    try:
        password_validation.validate_password(pw, u)
    except DjangoValidationError as e:
        raise ValidationError(" ".join(e.messages))
    u.set_password(pw)
    u.must_change_password = True   # a password set by an administrator is temporary
    u.password_changed_at = timezone.now()


@api_view(["GET", "POST"])
def users(request):
    require_admin(request.user)
    if request.method == "POST":
        d = request.data
        email = _valid_email(d.get("email"))
        if User.objects.filter(email=email).exists():
            raise ValidationError("That e-mail is already used.")
        u = User(email=email, full_name=_clean_text(d.get("full_name"), 150), job_title=_clean_text(d.get("job_title"), 150),
                 business_unit=_clean_text(d.get("business_unit"), 80),
                 global_role=d.get("global_role", "") if d.get("global_role", "") in R.codes("global") else "")
        u.department = _department(u.global_role, d.get("department"))
        if not u.full_name:
            raise ValidationError("Enter the person's full name.")
        _set_password(u, d.get("password"))
        u.save()
        security.event("user_created", request, request.user, target=u.email, role=u.global_role or "-")
        _set_memberships(u, d.get("memberships", []))
        audit(None, request.user, "ADMIN", "user", u.pk, "User created")
        return Response(user_dict(u), status=201)
    qs = User.objects.prefetch_related("memberships__project").all()
    p = request.query_params
    if p.get("q"):
        qs = qs.filter(Q(full_name__icontains=p["q"]) | Q(email__icontains=p["q"]) | Q(job_title__icontains=p["q"]))
    if p.get("project"):
        qs = qs.filter(memberships__project_id=p["project"])
    if p.get("role"):
        qs = qs.filter(Q(global_role=p["role"]) | Q(memberships__role=p["role"]))
    if p.get("status") in ("active", "inactive"):
        qs = qs.filter(is_active=p["status"] == "active")
    if p.get("email_notifications") in ("role", "on", "off"):
        qs = qs.filter(email_notifications=p["email_notifications"])
    o = p.get("ordering") or "full_name"
    qs = qs.distinct().order_by(o if o.lstrip("-") in USER_SORTABLE else "full_name")
    pager = StandardPagination()
    page = pager.paginate_queryset(qs, request)
    resp = pager.get_paginated_response([user_dict(u) for u in page])
    resp.data["summary"] = {
        "total": User.objects.count(), "active": User.objects.filter(is_active=True).count(),
        "pd": ProjectMembership.objects.filter(role="PD").count(), "pcm": ProjectMembership.objects.filter(role="PCM").count(),
        "executives": User.objects.filter(global_role__in=[c for c in R.with_perm("see_all_projects", "global") if not R.has(c, "administer")]).count(),
        "projects_without_pd": Project.objects.filter(is_active=True).exclude(memberships__role="PD").count(),
        "projects_without_pcm": Project.objects.filter(is_active=True).exclude(memberships__role="PCM").count(),
    }
    return resp


def _set_memberships(u, rows):
    with transaction.atomic():
        keep = set()
        for r in rows or []:
            pid, role = r.get("project_id"), r.get("role")
            if not pid or role not in R.codes("project"):
                continue
            keep.add(int(pid))
            if role == "PD":
                ProjectMembership.objects.filter(project_id=pid, role="PD").exclude(user=u).update(role="PLAN")
            ProjectMembership.objects.update_or_create(user=u, project_id=pid, defaults={"role": role, "department": _department(role, r.get("department"))})
        ProjectMembership.objects.filter(user=u).exclude(project_id__in=keep).delete()


@api_view(["GET", "PATCH"])
def user_detail(request, user_id):
    require_admin(request.user)
    u = get_object_or_404(User, pk=user_id)
    if request.method == "PATCH":
        d = request.data
        revoke = False
        for k, n in (("full_name", 150), ("job_title", 150), ("business_unit", 80)):
            if k in d:
                setattr(u, k, _clean_text(d[k], n))
        if "email" in d:
            email = _valid_email(d["email"])
            if User.objects.filter(email=email).exclude(pk=u.pk).exists():
                raise ValidationError("That e-mail is already used.")
            u.email = email
        if "global_role" in d:
            new_role = d["global_role"] if d["global_role"] in R.codes("global") else ""
            if u.pk == request.user.pk and R.has(u.global_role, "administer") and not R.has(new_role, "administer") and not u.is_superuser:
                raise ValidationError("You cannot remove your own administrator role.")
            if new_role != u.global_role:
                security.event("role_changed", request, request.user, target=u.email, role_from=u.global_role or "-", role_to=new_role or "-")
            u.global_role = new_role
        if "global_role" in d or "department" in d:
            u.department = _department(u.global_role, d.get("department", u.department))
        if "email_notifications" in d:
            if d["email_notifications"] not in ("role", "on", "off"):
                raise ValidationError({"email_notifications": ["Choose Follow the role, Always or Never."]})
            u.email_notifications = d["email_notifications"]
        if "is_active" in d:
            if u.pk == request.user.pk and not d["is_active"]:
                raise ValidationError("You cannot deactivate yourself.")
            if u.is_active and not d["is_active"]:
                revoke = True
                security.event("user_deactivated", request, request.user, target=u.email)
            u.is_active = bool(d["is_active"])
        if d.get("unlock"):
            u.locked_until, u.failed_logins = None, 0
            security.event("user_unlocked", request, request.user, target=u.email)
        if d.get("password"):
            _set_password(u, d["password"])
            revoke = True
            security.event("password_reset_by_admin", request, request.user, target=u.email)
        u.save()
        if revoke:
            security.revoke_tokens(u)
        if "memberships" in d:
            _set_memberships(u, d["memberships"])
        audit(None, request.user, "ADMIN", "user", u.pk, "User updated")
    return Response(user_dict(u))


# ---------------------------------------------------------------- lookups & settings (admin edits, everyone reads)
@api_view(["GET"])
def lookup_lists(request):
    out = []
    for l in LookupList.objects.prefetch_related("values__created_by", "values__added_on_project"):
        use = lk.usage(l.key)
        vals = list(l.values.all())
        groups = {}
        for v in vals:
            groups.setdefault("".join(ch for ch in v.value.lower() if ch.isalnum() or ord(ch) > 127), []).append(v.value)
        out.append({"key": l.key, "label": l.label, "group": l.group, "used_in": l.used_in, "locked": l.locked, "classified": l.classified,
                    "duplicates": [g for g in groups.values() if len(g) > 1],
                    "values": [{"id": v.id, "value": v.value, "description": v.description, "classification": v.classification, "is_active": v.is_active,
                                "sort_order": v.sort_order, "usage": use.get(v.value, 0),
                                "added_by": v.created_by.full_name if v.created_by else "", "added_on": v.added_on_project.code if v.added_on_project else ""}
                               for v in vals]})
    return Response({"lists": out, "groups": dict(LookupList.GROUPS), "can_edit": request.user.is_admin})


@api_view(["POST"])
def lookup_values(request, key):
    require_admin(request.user)
    l = get_object_or_404(LookupList, key=key)
    require(not l.locked, "This list drives calculations and is fixed.")
    values = request.data.get("values") or [request.data.get("value")]
    n = 0
    start = l.values.count()
    for v in values:
        v = (v or "").strip()
        if v and not l.values.filter(value=v).exists():
            LookupValue.objects.create(list=l, value=v[:200], description=request.data.get("description", "") if len(values) == 1 else "",
                                       classification=request.data.get("classification", ""), sort_order=start + n, created_by=request.user)
            n += 1
    return Response({"added": n})


@api_view(["PATCH", "DELETE"])
def lookup_value(request, pk):
    require_admin(request.user)
    v = get_object_or_404(LookupValue, pk=pk)
    if request.method == "DELETE":
        require(not v.list.locked, "This list is fixed.")
        require(lk.usage(v.list.key).get(v.value, 0) == 0, "This value is in use — deactivate it instead.")
        audit(None, request.user, "ADMIN", "lookup", v.list.key, "Value deleted", [{"field": "value", "from": v.value, "to": ""}])
        v.delete()
        return Response(status=204)
    for k in ("description", "classification", "is_active"):
        if k in request.data:
            if k == "is_active" and v.list.locked:
                continue
            setattr(v, k, request.data[k])
    v.save()
    return Response({"ok": True})


@api_view(["POST"])
def lookup_value_rename(request, pk):
    require_admin(request.user)
    v = get_object_or_404(LookupValue, pk=pk)
    require(not v.list.locked, "This list is fixed.")
    new = (request.data.get("value") or "").strip()
    if not new:
        raise ValidationError("Enter the new value.")
    old = v.value
    n, merged = lk.rename(v, new)
    audit(None, request.user, "ADMIN", "lookup", v.list.key, "Merged" if merged else "Renamed", [{"field": "value", "from": old, "to": new}], f"{n} records updated")
    return Response({"updated": n, "merged": merged})


@api_view(["POST"])
def lookup_reorder(request, key):
    require_admin(request.user)
    l = get_object_or_404(LookupList, key=key)
    ids = request.data.get("ids") or []
    if request.data.get("alphabetical"):
        ids = list(l.values.order_by("value").values_list("id", flat=True))
    for i, pk in enumerate(ids):
        LookupValue.objects.filter(list=l, pk=pk).update(sort_order=i)
    return Response({"ok": True})


@api_view(["GET", "PUT"])
def system_settings(request):
    s = SystemSetting.get()
    if request.method == "PUT":
        require_admin(request.user)
        d = request.data
        errors = {}
        before = settings_dict(s)
        old_limit = s.critical_limit
        labels = {"weeks_4w": ("4 weeks", 1, 60), "weeks_4m": ("4 months", 1, 60),
                  "due_soon_days": ("“Due soon” window", 1, 365), "case_stale_days": ("Stale acceptance case", 1, 365),
                  "clearance_buffer_days": ("Clearance buffer", 0, 90), "near_critical_days": ("Near-critical range", 0, 365),
                  "critical_limit": ("Critical float limit", -365, 365), "week_start_day": ("Week start day", 0, 6),
                  "ni_confirm_hours": ("No Issue classification window (hours)", 1, 720), "la_confirm_hours": ("Look-ahead confirmation window (hours)", 1, 720),
                  "not_ours_days": ("Not Our Responsibility window (days)", 0, 60), "overdue_escalation_days": ("Overdue escalation after (days)", 0, 60)}
        if "reminder_days" in d:
            raw = d["reminder_days"]
            vals = raw if isinstance(raw, list) else str(raw or "").replace(";", ",").split(",")
            try:
                days = sorted({int(str(x).strip()) for x in vals if str(x).strip()}, reverse=True)
            except ValueError:
                days = None
            if not days or any(not 0 <= x <= 90 for x in days) or len(days) > 6:
                errors["reminder_days"] = ["Enter one to six numbers of days from 0 to 90, e.g. 7, 1."]
            else:
                s.reminder_days = days
        for k, (label, lo, hi) in labels.items():
            if k in d:
                try:
                    v = int(str(d[k]).strip())
                except ValueError:
                    errors[k] = [f"{label} must be a whole number."]
                    continue
                if not lo <= v <= hi:
                    errors[k] = [f"{label} must be between {lo} and {hi}."]
                    continue
                setattr(s, k, v)
        for k, label in (("risk_medium", "Medium threshold"), ("risk_high", "High threshold"), ("risk_critical", "Critical threshold")):
            if k in d:
                v = to_dec(d[k])
                if v is None or v < 0:
                    errors[k] = [f"{label} must be a positive amount."]
                    continue
                setattr(s, k, v)
        if "currency" in d:
            if d["currency"] not in CURRENCIES:
                errors["currency"] = ["Choose Saudi Riyal (SAR) or US Dollar (USD)."]
            else:
                s.currency = d["currency"]
        if "money_scale" in d:
            if d["money_scale"] not in dict(MONEY_SCALES):
                errors["money_scale"] = ["Choose automatic, thousands (K), millions (M) or the full amount."]
            else:
                s.money_scale = d["money_scale"]
        if "usd_rate" in d:
            r = to_dec(d["usd_rate"], 4)
            if r is None or not (Decimal("0.01") <= r <= Decimal("1000")):
                errors["usd_rate"] = ["Exchange rate must be a number between 0.01 and 1000 (SAR per 1 USD)."]
            else:
                s.usd_rate = r
        if not errors and not (s.weeks_4w <= s.weeks_4m):
            errors["weeks_4m"] = ["Horizons must grow: 4 weeks ≤ 4 months."]
        if "crr_target" in d:
            try:
                v = int(d["crr_target"])
                if not 1 <= v <= 100:
                    raise ValueError
                s.crr_target = v
            except (TypeError, ValueError):
                errors["crr_target"] = ["Enter a percentage from 1 to 100."]
        if errors:
            raise ValidationError(errors)
        for k in ("ni_auto_confirm", "allow_team_add_values", "require_action_dates", "block_no_issue_constraints", "lock_master_after_import",
                  "import_skip_hidden_sheets", "import_skip_hidden_columns", "la_require_remarks_action_date", "la_4m_data_date_check"):
            if k in d:
                setattr(s, k, str(d[k]).lower() in ("1", "true"))
        choices = {"same_date_precedence": ("4w", "4m", "latest"), "register_scope": ("both", "4w", "4m")}
        changed_plan = False
        for k, ok in choices.items():
            if k in d:
                if d[k] not in ok:
                    raise ValidationError({k: ["Choose one of the listed options."]})
                changed_plan |= getattr(s, k) != d[k]
                setattr(s, k, d[k])
        if not (s.risk_medium <= s.risk_high <= s.risk_critical):
            raise ValidationError("Risk thresholds must increase: Medium ≤ High ≤ Critical.")
        s.save()
        after = settings_dict(s)
        diff = [{"field": k, "from": before.get(k), "to": after[k]} for k in after if k not in ("updated_at", "currencies") and before.get(k) != after[k]]
        audit(None, request.user, "ADMIN", "settings", 1, "Settings updated", diff)
        if s.critical_limit != old_limit or changed_plan:   # re-flag critical activities / re-apply readiness, then re-sync the registers
            from apps.controls.services import sync_all
            from apps.lookahead.services import apply_readiness
            for proj in Project.objects.all():
                proj.activities.update(critical=False)
                proj.activities.filter(critical_value__lte=s.critical_limit).update(critical=True)
                if changed_plan:
                    apply_readiness(proj)
                sync_all(proj, request.user, "ADMIN")
    return Response(settings_dict(s))


@api_view(["GET", "PUT"])
def data_rules(request):
    """Import & data rules: duplicates, rows with errors, required fields, validation checks — per file type."""
    if request.method == "PUT":
        require_admin(request.user)
        datarules.save_rules(request.data)
        audit(None, request.user, "ADMIN", "settings", 1, "Import & data rules updated")
    return Response(datarules.catalog())


@api_view(["GET"])
def data_quality(request, project_id):
    """Run the same duplicate and validation checks used at import on the data already stored."""
    p, role = project_and_role(request, project_id)
    kind = request.query_params.get("kind", "ms")
    if kind not in datarules.KINDS:
        raise ValidationError("Unknown data type.")
    cfg = {**datarules.rules(kind), "similar": True}
    F = datarules.fields(kind)
    qs = shown(p, Activity).filter(in_master=True) if kind == "ms" else shown(p, Activity).filter(Q(in_4w=True) | Q(in_4m=True))
    codes = getattr(p, "codes", None)
    rows = []
    K = datarules.KEY[kind]
    for o in qs:
        r = {k: getattr(o, k, None) for k in F}
        if codes:  # all-projects view: the same code in two projects is not a duplicate
            r[K] = f"{codes.get(o.project_id, '?')} · {r[K]}"
        rows.append(r)
    stored_cfg = cfg
    rep = datarules.public(datarules.analyse(kind, rows, stored_cfg, columns=None))
    rep.pop("blocking", None)
    rep["records"] = len(rows)
    rep["project_codes"] = codes or {}
    return Response(rep)


# ---------------------------------------------------------------- inbox, notifications, alerts
@api_view(["GET"])
@cached("user")
def inbox(request):
    u = request.user
    out = {"register": [], "cost_reduction": [], "decisions": [], "not_escalated": [], "returned": [], "drafts": [], "my_constraints": [],
           "escalated": [], "no_issue": [], "ni_review": [], "lookahead": [], "requests": [], "department": [], "no_department": [], "my_tasks": [],
           "tasks_attention": []}
    from apps.controls.models import OPEN_STATES, Constraint
    from apps.controls.services import c_dict
    scope = scoped_projects(request)
    # approvals of a page kept to administrators are not listed for others (they could not open it)
    for c in Constraint.objects.filter(owner_user=u, project__in=scope, status="open").select_related("project", "owner_user")[:50]:
        if c.schedule and c.schedule not in shown_schedules(c.project):
            continue
        out["my_constraints"].append(c_dict(c))
    for p in scope:
        r = role_on(u, p)
        if can(r, "approve_readiness"):
            n = shown(p, Activity).filter(approval="submitted").count()
            if n:
                out["register"].append({"project": p.code, "project_id": p.id, "count": n})
        if can(r, "submit_cases"):
            for c in p.cases.filter(sched_q(p)).filter(step="cr"):
                out["cost_reduction"].append({"project": p.code, "project_id": p.id, "id": c.id, "number": c.number, "party": c.party,
                                              "value": float(c.value_to_accept), "risk": c.risk, "since": c.step_since})
            ne = la.not_escalated(p, "v4m")
            if ne:
                out["not_escalated"].append({"project": p.code, "project_id": p.id, "count": len(ne), "value": float(sum(a.v4m for a in ne))})
        if can(r, "confirm_no_issue"):      # No Issue activities waiting for the PM
            from django.db.models import Min
            x = shown(p, Activity).filter(status="No Issue", ni_state="pending").aggregate(n=Count("id"), due=Min("ni_due"))
            if x["n"]:
                out["no_issue"].append({"project": p.code, "project_id": p.id, "count": x["n"], "due": x["due"]})
        if can(r, "review_no_issue"):       # Not Confirmed by the PM: return or classify
            n = shown(p, Activity).filter(status="No Issue", ni_state="not_confirmed").count()
            if n:
                out["ni_review"].append({"project": p.code, "project_id": p.id, "count": n})
        if can(r, "confirm_lookahead"):
            conf = p.la_confirmations.filter(status="open").first()
            if conf:
                out["lookahead"].append({"project": p.code, "project_id": p.id, "requested_at": conf.requested_at, "due": conf.due_at,
                                         "overdue": conf.due_at < timezone.now()})
        if can(r, "manage_constraints"):
            from apps.controls.models import ConstraintRequest
            for q in ConstraintRequest.objects.filter(status="pending", constraint__project=p).select_related("constraint__project", "requested_by"):
                out["requests"].append({"project": p.code, "project_id": p.id, "id": q.constraint_id, "number": q.constraint.number, "title": q.constraint.title,
                                        "kind": q.kind, "kind_label": q.get_kind_display(), "department": q.department, "at": q.requested_at})
        dept = department_of(u, p, r) if R.department_scope(r) else ""
        if dept:                            # Site Department · Focal Point · Head of Department: the department's open constraints
            from datetime import timedelta
            t = timezone.localdate()
            x = p.constraints.filter(constraint_q(p)).filter(status__in=OPEN_STATES, owner_party=dept).aggregate(
                n=Count("id"), late=Count("id", filter=Q(required_by__lt=t)), soon=Count("id", filter=Q(required_by__gte=t, required_by__lte=t + timedelta(days=7))))
            if x["n"]:
                out["department"].append({"project": p.code, "project_id": p.id, "count": x["n"], "overdue": x["late"], "due_7": x["soon"], "department": dept})
        from apps.controls.models import ConstraintTask, SubTask
        for t in ConstraintTask.objects.filter(project=p, assignee=u, status__in=("open", "in_progress")).select_related("constraint").order_by("due_date"):
            out["my_tasks"].append({"project": p.code, "project_id": p.id, "id": t.id, "number": t.number, "title": t.title, "progress": t.progress,
                                    "due": t.due_date, "overdue": bool(t.due_date and t.due_date < timezone.localdate()), "constraint": t.constraint.number,
                                    "kind": "task"})
        for s in SubTask.objects.filter(task__project=p, assignee=u, status__in=("open", "in_progress"), task__status__in=("open", "in_progress")).select_related(
                "task__constraint", "task__project").order_by("due_date"):
            out["my_tasks"].append({"project": p.code, "project_id": p.id, "id": s.task_id, "number": s.number, "title": s.title, "progress": s.progress,
                                    "due": s.due_date, "overdue": bool(s.due_date and s.due_date < timezone.localdate()), "constraint": s.task.constraint.number,
                                    "kind": "subtask"})
        if can(r, "manage_tasks") and dept:
            mine = ConstraintTask.objects.filter(project=p, department=dept, status__in=("open", "in_progress"))
            x = mine.aggregate(none=Count("id", filter=Q(assignee__isnull=True)), late=Count("id", filter=Q(due_date__lt=timezone.localdate())))
            no_task = (p.constraints.filter(constraint_q(p)).filter(status__in=OPEN_STATES, owner_party=dept)
                       .exclude(tasks__status__in=("open", "in_progress")).exclude(requests__status="pending", requests__kind="tasks").distinct().count())
            if x["none"] or x["late"] or no_task:
                out["tasks_attention"].append({"project": p.code, "project_id": p.id, "unassigned": x["none"], "overdue": x["late"], "no_task": no_task,
                                               "department": dept})
        if can(r, "manage_constraints"):    # the PCM: open constraints with no department yet
            from .departments import NO_DEPARTMENT
            n = p.constraints.filter(constraint_q(p)).filter(status__in=OPEN_STATES, owner_party__in=NO_DEPARTMENT, owner_user__isnull=True).count()
            if n:
                out["no_department"].append({"project": p.code, "project_id": p.id, "count": n})
        for lvl in [lv for lv, perm in ESCALATION.items() if lv > 1 and can(r, perm)]:
            for c in p.constraints.filter(constraint_q(p)).filter(status__in=OPEN_STATES, escalation=lvl).select_related("project", "owner_user"):
                out["escalated"].append(c_dict(c))
        if can(r, "draft_readiness"):
            for state, key in (("returned", "returned"), ("draft", "drafts")):
                n = shown(p, Activity).filter(approval=state).count()
                if n:
                    out[key].append({"project": p.code, "project_id": p.id, "count": n})
        for step in [st for st, perm in STEP_PERM.items() if can(r, perm)]:
            for c in p.cases.filter(sched_q(p)).filter(step=step):
                out["decisions"].append({"project": p.code, "project_id": p.id, "id": c.id, "number": c.number, "party": c.party,
                                         "value": float(c.value_to_accept), "risk": c.risk, "since": c.step_since, "horizon": HORIZONS[c.horizon]})
    out["total"] = (sum(x["count"] for x in out["register"]) + len(out["cost_reduction"]) + len(out["decisions"])
                    + sum(x["count"] for x in out["returned"]) + len(out["my_constraints"]) + len(out["escalated"])
                    + sum(x["count"] for x in out["no_issue"]) + sum(x["count"] for x in out["ni_review"]) + len(out["lookahead"]) + len(out["requests"])
                    + len(out["my_tasks"]))
    return Response(out)


@api_view(["GET", "POST"])
def notifications(request):
    qs = Notification.objects.filter(user=request.user).select_related("project")
    code = (request.query_params.get("project") or request.data.get("project") or "").strip() if request.method == "POST" else ""
    if code and code.upper() != "ALL":
        qs = qs.filter(Q(project__code=code) | Q(project__isnull=True))
    if request.method == "POST":
        ids = request.data.get("ids")
        (qs.filter(pk__in=ids) if ids else qs).update(is_read=True)
        return Response({"unread": qs.filter(is_read=False).count()})
    code = (request.query_params.get("project") or "").strip()
    if code and code.upper() != "ALL":   # notifications of the chosen project, plus general ones
        qs = qs.filter(Q(project__code=code) | Q(project__isnull=True))
    base = qs
    if request.query_params.get("unread") == "1":
        qs = qs.filter(is_read=False)
    if request.query_params.get("level"):
        qs = qs.filter(level=request.query_params["level"])
    if request.query_params.get("cc") in ("0", "1"):
        qs = qs.filter(cc=request.query_params["cc"] == "1")
    pager = StandardPagination()
    page = pager.paginate_queryset(qs, request)
    resp = pager.get_paginated_response([{"id": n.id, "level": n.level, "title": n.title, "body": n.body, "link": n.link, "is_read": n.is_read, "cc": n.cc, "email_status": n.email_status, "email_status_label": n.get_email_status_display() if n.email_status else "", "email_to": n.email_to, "email_note": n.email_note,
                                          "project": n.project.code if n.project else None, "at": n.created_at} for n in page])
    resp.data["unread"] = base.filter(is_read=False).count()
    return resp


@api_view(["GET"])
@cached("user")
def alerts(request):
    """Live warnings computed from the data (not stored): what needs attention now, for the projects this user works on."""
    u = request.user
    s = SystemSetting.get()
    out = []
    stale = timezone.now() - dt.timedelta(days=s.case_stale_days)

    def add(level, p, title, body, link):
        out.append({"level": level, "project": p.code, "title": title, "body": body, "link": link})

    for p in scoped_projects(request):
        r = role_on(u, p)
        watch = can(r, "submit_cases") or can(r, "see_all_projects")
        if watch or any(can(r, x) for x in STEP_PERM.values()):
            for c in p.cases.filter(sched_q(p)).exclude(step="done").filter(step_since__lt=stale):
                if watch or can(r, STEP_PERM.get(c.step, "-")):
                    add("danger", p, f"{c.number} waiting more than {s.case_stale_days} days", f"{c.party} · {la.case_label(c)}", f"/p/{p.code}/lookahead/acceptance/{c.id}")
        if can(r, "approve_readiness") or can(r, "draft_readiness"):
            ne = la.not_escalated(p, "v4m")
            if ne and can(r, "submit_cases"):
                add("danger", p, f"{len(ne)} uncontrolled activities not submitted for acceptance", f"{money_m(sum(a.v4m for a in ne))} (4-months value)", f"/p/{p.code}/lookahead/acceptance")
            n = shown(p, Activity).filter(Q(status="") & Q(in_4w=True)).count()
            if n:
                add("warning", p, f"{n} activities in the 4-week window have no readiness", "Enter readiness before the weekly review", f"/p/{p.code}/lookahead/4w?flag=need#activities")
            iss = shown(p, Activity).filter(Q(in_4w=True) | Q(in_4m=True), status="No Issue").filter(
                Q(c_sub=True) | Q(c_mat=True) | Q(c_design=True) | Q(c_permits=True) | Q(c_site=True) | Q(c_manpower=True) | Q(c_plant=True) | Q(c_hse=True) | Q(c_quality=True) | Q(c_commercial=True)).count()
            if iss:
                add("danger", p, f"{iss} data validation issue{'s' if iss > 1 else ''} — No Issue with constraints selected", "Clear the constraints or correct the readiness", f"/p/{p.code}/lookahead/4m?flag=issue#activities")
        if r and r != "ALL" and not (R.has(r, "administer") and not R.has(r, "edit_constraints")):
            from apps.controls.models import OPEN_STATES
            t = timezone.localdate()
            opn = p.constraints.filter(constraint_q(p)).filter(status__in=OPEN_STATES)
            co = opn.filter(required_by__lt=t)
            crit = co.filter(Q(critical=True) | Q(priority="Critical")).count()
            if crit:
                add("danger", p, f"{crit} critical constraint{'s' if crit > 1 else ''} past the required clearance date",
                    "Now an issue — escalate and recover the work front", f"/p/{p.code}/constraints-management?overdue=1&critical=1")
            if co.count() - crit > 0:
                add("warning", p, f"{co.count() - crit} constraint{'s' if co.count() - crit > 1 else ''} overdue", "Past the required clearance date",
                    f"/p/{p.code}/constraints-management?overdue=1")
            if can(r, "manage_constraints"):
                un = opn.filter(owner_party="", owner_user__isnull=True).count()
                if un:
                    add("warning", p, f"{un} constraint{'s' if un > 1 else ''} without an owner", "Assign a responsible party",
                        f"/p/{p.code}/constraints-management?unassigned=1")
    if u.is_admin:
        for p in Project.objects.filter(is_active=True):
            roles = set(p.memberships.values_list("role", flat=True))
            if "PD" not in roles or "PCM" not in roles:
                out.append({"level": "danger", "project": p.code, "title": f"{p.code} has no {'Project Director' if 'PD' not in roles else 'PCM'}",
                            "body": "Every project needs a PD and a PCM", "link": "/admin/users?tab=teams"})
    order = {"danger": 0, "warning": 1, "info": 2}
    out.sort(key=lambda x: order[x["level"]])
    return Response({"alerts": out, "danger": sum(1 for a in out if a["level"] == "danger"), "warning": sum(1 for a in out if a["level"] == "warning")})


@api_view(["GET"])
@cached("user")
def portfolio(request):
    ps = list(scoped_projects(request).select_related("locked_by"))
    rows = [project_dict(p, request.user, True) for p in ps]
    tot = {k: sum(r["stats"][k] for r in rows) for k in ("activities", "v4w", "v4m", "uncontrolled_4m", "awaiting_pd", "cases_open",
                                                       "c_open", "c_overdue", "c_critical", "critical_acts", "no_issue", "no_issue_confirmed")}
    cases = AcceptanceCase.objects.filter(project__in=ps)
    return Response({"projects": rows, "totals": tot,
                     "cases_by_step": {r["step"]: r["n"] for r in cases.values("step").annotate(n=Count("id"))},
                     "status_4m": {k: sum(r["stats"]["status_4m"].get(k, 0) for r in rows) for k in ("No Issue", "Controlled", "Uncontrolled", "Not set")}})


# ---------------------------------------------------------------- audit trail
AUDIT_ENTITIES = {"activity": "Activity", "constraint": "Constraint", "case": "Acceptance case",
                  "eng": "Engineering drawing (retired in 6.0)", "proc": "Procurement item (retired in 6.0)",
                  "project": "Project & imports", "team": "Project team", "user": "User", "lookup": "Lookup list", "settings": "System settings",
                  "auth": "Sign-in & security"}


def audit_queryset(request):
    """Audit entries the user may see, filtered by the query string. Administrators (and roles that see every project) see
    everything; a project's PD and PCM see the entries of their projects; nobody else sees the trail."""
    from .models import AuditLog
    u, qp = request.user, request.query_params
    qs = AuditLog.objects.select_related("user")
    if not u.sees_all_projects:
        mine = [m.project_id for m in u.memberships.filter(role__in=R.with_perm("view_audit", "project"))]
        require(bool(mine), "Your role does not give access to the audit trail.")
        qs = qs.filter(project_id__in=mine)
    elif not u.is_admin:
        require(R.has(u.global_role, "view_audit") or bool(u.memberships.filter(role__in=R.with_perm("view_audit", "project")).exists()),
                "Your role does not give access to the audit trail.")
        if not R.has(u.global_role, "view_audit"):
            qs = qs.filter(project_id__in=[m.project_id for m in u.memberships.filter(role__in=R.with_perm("view_audit", "project"))])
        else:
            qs = qs.exclude(project__isnull=True)
    code = (qp.get("project") or "").strip()
    if code and code.upper() != "ALL":
        qs = qs.filter(Q(project__code=code) | Q(project_code=code))
    if qp.get("entity"):
        qs = qs.filter(entity=qp["entity"])
    if qp.get("user"):
        qs = qs.filter(user_name__icontains=qp["user"][:100])
    if qp.get("q"):
        t = qp["q"][:100]
        qs = qs.filter(Q(action__icontains=t) | Q(note__icontains=t) | Q(entity_id__icontains=t) | Q(project_code__icontains=t))
    for k, op in (("date_from", "gte"), ("date_to", "lte")):
        d = to_date(qp.get(k)) if qp.get(k) else None
        if d:
            qs = qs.filter(**{f"created_at__date__{op}": d})
    return qs


def audit_row(a):
    return {"id": a.id, "at": a.created_at, "user": a.user.full_name if a.user else (a.user_name or "System"), "role": a.role, "entity": a.entity,
            "entity_label": AUDIT_ENTITIES.get(a.entity, a.entity.title()), "entity_id": a.entity_id, "action": a.action, "changes": a.changes,
            "note": a.note, "project": a.project_code or (a.project.code if a.project_id and a.project else ""), "ip": a.ip or "",
            "sealed": bool(a.hash)}


@api_view(["GET"])
def audit_trail(request):
    """Administration → Audit trail: every recorded change, sign-in and decision, filterable and exportable."""
    qs = audit_queryset(request)
    pager = StandardPagination()
    page = pager.paginate_queryset(qs, request)
    resp = pager.get_paginated_response([audit_row(a) for a in page])
    resp.data["entities"] = AUDIT_ENTITIES
    resp.data["can_verify"] = request.user.is_admin
    return resp


@api_view(["POST"])
def audit_verify(request):
    """Recompute the hash chain of the audit trail (administrators)."""
    require_admin(request.user)
    from .services import verify_chain
    r = verify_chain()
    audit(None, request.user, "ADMIN", "settings", "audit", "Audit trail integrity checked", note=f"{r['checked']} entr{'y' if r['checked'] == 1 else 'ies'} checked · {'intact' if r['ok'] else 'CHANGED'}")
    return Response(r)


@api_view(["GET"])
def audit_log(request, project_id):
    p, role = project_and_role(request, project_id)
    from .models import AuditLog
    qs = AuditLog.objects.filter(project=p).select_related("user")
    if request.query_params.get("entity"):
        qs = qs.filter(entity=request.query_params["entity"])
    pager = StandardPagination()
    page = pager.paginate_queryset(qs, request)
    return pager.get_paginated_response([audit_row(a) for a in page])


# ---------- System settings → E-mail notifications (administrators only) ----------
def _email_dict(es):
    from . import mailer
    return {"enabled": es.enabled, "host": es.host, "port": es.port, "security": es.security, "username": es.username,
            "password_set": bool(es.password_enc), "password_readable": mailer.decrypt(es.password_enc) is not None,
            "from_email": es.from_email, "from_name": es.from_name, "reply_to": es.reply_to, "timeout": es.timeout, "app_url": es.app_url,
            "roles": [c for c, r in R.all_roles().items() if r["email_notify"] and r["is_active"]], "min_level": es.min_level,
            "user_overrides": {"on": User.objects.filter(email_notifications="on").count(), "off": User.objects.filter(email_notifications="off").count()},
            "last_test_at": es.last_test_at, "last_test_ok": es.last_test_ok, "last_test_message": es.last_test_message,
            "last_sent_at": es.last_sent_at, "last_error_at": es.last_error_at, "last_error": es.last_error,
            "security_options": EmailSetting.SECURITY, "level_options": EmailSetting._meta.get_field("min_level").choices,
            "role_options": [[c, R.label(c), R.get(c)["scope"]] for c in R.codes()], "updated_at": es.updated_at}


def _email_values(d, es, errors):
    """Validate the e-mail form; returns the cleaned values (password handled by the caller)."""
    import re
    from django.core.exceptions import ValidationError as DjValidationError
    from django.core.validators import URLValidator, validate_email
    from . import mailer
    v = {}
    if "host" in d:
        h = str(d["host"] or "").strip()
        if h and not re.fullmatch(r"[A-Za-z0-9.-]{1,253}", h):
            errors["host"] = ["Enter the server name only, e.g. smtp.office365.com (no http://, spaces or port)."]
        v["host"] = h
    if "port" in d:
        try:
            p = int(str(d["port"]).strip())
            if not 1 <= p <= 65535:
                raise ValueError
            v["port"] = p
        except ValueError:
            errors["port"] = ["Enter a port between 1 and 65535 — usually 587 (STARTTLS) or 465 (SSL/TLS)."]
    if "security" in d:
        if d["security"] not in dict(EmailSetting.SECURITY):
            errors["security"] = ["Choose STARTTLS, SSL/TLS or None."]
        v["security"] = d["security"]
    for k, label in (("from_email", "From address"), ("reply_to", "Reply-to address")):
        if k in d:
            x = str(d[k] or "").strip()
            if x:
                try:
                    validate_email(x)
                except DjValidationError:
                    errors[k] = [f"{label} is not a valid e-mail address."]
            v[k] = x
    for k, n in (("username", 255), ("from_name", 100)):
        if k in d:
            v[k] = str(d[k] or "").strip()[:n]
    if "timeout" in d:
        try:
            t = int(str(d["timeout"]).strip())
            if not 5 <= t <= 120:
                raise ValueError
            v["timeout"] = t
        except ValueError:
            errors["timeout"] = ["Timeout must be between 5 and 120 seconds."]
    if "app_url" in d:
        u = str(d["app_url"] or "").strip().rstrip("/")
        if u:
            try:
                URLValidator(schemes=["https", "http"])(u)
            except DjValidationError:
                errors["app_url"] = ["Enter the full address of IPCM, e.g. https://ayn-ipcm.onrender.com"]
        v["app_url"] = u
    if "roles" in d:
        r = d["roles"]
        if not isinstance(r, list) or any(x not in R.codes() for x in r):
            errors["roles"] = ["Choose roles from the list."]
        else:
            v["roles"] = list(r)
    if "min_level" in d:
        if d["min_level"] not in dict(EmailSetting._meta.get_field("min_level").choices):
            errors["min_level"] = ["Choose which notifications are e-mailed."]
        v["min_level"] = d["min_level"]
    if "enabled" in d:
        v["enabled"] = bool(d["enabled"])
    return v


@api_view(["GET", "PUT"])
def email_settings(request):
    from . import mailer
    require_admin(request.user)
    es = EmailSetting.get()
    if request.method == "PUT":
        d = request.data
        errors = {}
        v = _email_values(d, es, errors)
        pw = d.get("password") or ""
        if len(pw) > 512:
            errors["password"] = ["The password is too long."]
        role_pick = v.pop("roles", None)       # stored on each Role (e-mail switch), not on EmailSetting
        after = {**{k: getattr(es, k) for k in v}, **v}
        if after.get("enabled", es.enabled):
            for k, msg in (("host", "Enter the SMTP server to switch e-mail on."), ("from_email", "Enter the From address to switch e-mail on.")):
                if not after.get(k, getattr(es, k)) and k not in errors:
                    errors[k] = [msg]
            if role_pick is not None and not role_pick and not User.objects.filter(email_notifications="on").exists():
                errors["roles"] = ["Choose at least one role, or switch e-mails on for specific people."]
        if errors:
            raise ValidationError(errors)
        diff = [{"field": k, "from": getattr(es, k), "to": x} for k, x in v.items() if getattr(es, k) != x]
        for k, x in v.items():
            setattr(es, k, x)
        if role_pick is not None:
            from apps.accounts.models import Role
            before = sorted(c for c, r in R.all_roles().items() if r["email_notify"] and r["is_active"])
            Role.objects.filter(code__in=role_pick).update(email_notify=True)
            Role.objects.exclude(code__in=role_pick).update(email_notify=False)
            R.invalidate()
            if sorted(role_pick) != before:
                diff.append({"field": "e-mail roles", "from": ", ".join(before), "to": ", ".join(sorted(role_pick))})
        if pw:
            es.password_enc = mailer.encrypt(pw)
            diff.append({"field": "password", "from": "•••", "to": "changed"})
        elif d.get("clear_password"):
            es.password_enc = ""  # nosec B105 — removes the saved password
            diff.append({"field": "password", "from": "•••", "to": "removed"})
        es.save()
        if diff:
            audit(None, request.user, "ADMIN", "email_settings", 1, "E-mail settings updated", diff)
    return Response(_email_dict(es))


@api_view(["POST"])
def email_test(request):
    """Run the connection step by step with the form's values (saved values where a field is not sent) and send one test e-mail."""
    from django.core.validators import validate_email
    from django.core.exceptions import ValidationError as DjValidationError
    from . import mailer
    require_admin(request.user)
    es = EmailSetting.get()
    d = request.data
    errors = {}
    v = _email_values({k: d[k] for k in ("host", "port", "security", "username", "from_email", "from_name", "reply_to", "timeout") if k in d}, es, errors)
    to = str(d.get("to") or request.user.email or "").strip()
    try:
        validate_email(to)
    except DjValidationError:
        errors["to"] = ["Enter the e-mail address that should receive the test."]
    if errors:
        raise ValidationError(errors)
    cfg = mailer.config(es, {**v, "password": d.get("password") or None})
    r = mailer.diagnose(cfg, to)
    es.last_test_at, es.last_test_ok = timezone.now(), r["ok"]
    es.last_test_message = (f"Test e-mail sent to {to}." if r["ok"] else r["problem"] or "Failed")[:2000]
    es.save(update_fields=["last_test_at", "last_test_ok", "last_test_message"])
    audit(None, request.user, "ADMIN", "email_settings", 1, "E-mail test " + ("passed" if r["ok"] else "failed"), note=f"to {to} via {cfg['host']}:{cfg['port']}" + ("" if r["ok"] else f" — {r['problem']}"[:400]))
    return Response({**r, "to": to, "at": es.last_test_at})


# ---------- Administration → Roles & permissions ----------
def _role_dict(r, counts=None):
    from apps.accounts import roles as RR
    return {"code": r.code, "name": r.name, "scope": r.scope, "description": r.description, "permissions": [x for x in r.permissions if x in RR.PERM_CODES],
            "is_system": r.is_system, "is_active": r.is_active, "email_notify": r.email_notify, "sort": r.sort,
            "people": (counts or {}).get(r.code, 0), "updated_at": r.updated_at, "notifications": RR.NOTIFICATIONS.get(r.code, "") if r.is_system else "",
            "department_scope": r.department_scope, "department_scope_label": r.get_department_scope_display(),
            "customised": bool(r.is_system and (d := RR.defaults_of(r.code)) and (sorted(d["permissions"]) != sorted(r.permissions)
                                                                                     or d["department_scope"] != r.department_scope))}


def _clean_dept_scope(v, scope, errors):
    v = v or ""
    if v not in ("", "member", "head_office"):
        errors["department_scope"] = ["Choose how the role relates to departments."]
    elif v == "member" and scope != "project":
        errors["department_scope"] = ["A department per project needs a project role."]
    elif v == "head_office" and scope != "global":
        errors["department_scope"] = ["Following a department across projects needs a global role."]
    return v


def _role_counts():
    from django.db.models import Count
    c = {x["role"]: x["n"] for x in ProjectMembership.objects.filter(user__is_active=True).values("role").annotate(n=Count("user", distinct=True))}
    for x in User.objects.filter(is_active=True).exclude(global_role="").values("global_role").annotate(n=Count("id")):
        c[x["global_role"]] = c.get(x["global_role"], 0) + x["n"]
    return c


def _clean_perms(perms, scope, errors):
    from apps.accounts import roles as RR
    if not isinstance(perms, list) or any(p not in RR.PERM_CODES for p in perms):
        errors["permissions"] = ["Choose permissions from the list."]
        return []
    if scope == "project":
        bad = [RR.PERM_LABEL[p] for p in perms if dict((x[0], x[3]) for x in RR.PERMISSIONS)[p] == "global"]
        if bad:
            errors["permissions"] = [f"Organisation-wide permissions need a global role: {'; '.join(bad)}."]
    return [p for p in RR.PERM_CODES if p in perms]


@api_view(["GET", "POST"])
def roles(request):
    """Every role (built-in and custom) with its permissions and how many active people hold it; POST adds a custom role."""
    import re
    from apps.accounts import roles as RR
    from apps.accounts.models import Role
    require_admin(request.user)
    if request.method == "POST":
        d, errors = request.data, {}
        code = str(d.get("code") or "").strip().upper()
        if not re.fullmatch(r"[A-Z][A-Z0-9_]{1,19}", code):
            errors["code"] = ["Use 2–20 capital letters, digits or _, starting with a letter (e.g. QS, HSE_LEAD)."]
        elif Role.objects.filter(code=code).exists() or code in ("ALL",):
            errors["code"] = ["That code is already used."]
        name = _clean_text(d.get("name"), 80)
        if not name:
            errors["name"] = ["Enter the role name."]
        scope = d.get("scope") if d.get("scope") in ("project", "global") else None
        if not scope:
            errors["scope"] = ["Choose Project or Global."]
        perms = _clean_perms(d.get("permissions", []), scope, errors)
        dscope = _clean_dept_scope(d.get("department_scope"), scope, errors)
        if errors:
            raise ValidationError(errors)
        r = Role.objects.create(code=code, name=name, scope=scope, description=_clean_text(d.get("description"), 300), permissions=perms,
                                is_system=False, email_notify=bool(d.get("email_notify", True)), sort=500, department_scope=dscope)
        audit(None, request.user, "ADMIN", "role", code, "Role created", [{"field": "permissions", "from": "", "to": ", ".join(perms) or "none"}])
        security.event("role_created", request, request.user, target=code, perms=",".join(perms) or "-")
        return Response(_role_dict(r), status=201)
    counts = _role_counts()
    return Response({"roles": [_role_dict(r, counts) for r in Role.objects.all()],
                     "permissions": [{"code": c, "group": g, "label": l, "scope": sc} for c, g, l, sc in RR.PERMISSIONS],
                     "uncovered": [{"code": p, "label": RR.PERM_LABEL[p]} for p in RR.uncovered()],
                     "department_scopes": [list(x) for x in Role.DEPARTMENT_SCOPES]})


@api_view(["PATCH", "DELETE"])
def role_detail(request, code):
    from apps.accounts import roles as RR
    from apps.accounts.models import Role
    require_admin(request.user)
    r = get_object_or_404(Role, code=code)
    if request.method == "DELETE":
        require(not r.is_system, "Built-in roles cannot be deleted — switch them off instead.")
        n = ProjectMembership.objects.filter(role=r.code).count() + User.objects.filter(global_role=r.code).count()
        if n:
            raise ValidationError(f"{r.name} is still given to people. Change their role first, or switch the role off.")
        audit(None, request.user, "ADMIN", "role", r.code, "Role deleted", note=r.name)
        security.event("role_deleted", request, request.user, target=r.code)
        r.delete()
        return Response(status=204)
    d, errors, diff = request.data, {}, []
    if "name" in d:
        name = _clean_text(d["name"], 80)
        if not name:
            errors["name"] = ["Enter the role name."]
        elif name != r.name:
            diff.append({"field": "name", "from": r.name, "to": name})
            r.name = name
    if "description" in d:
        r.description = _clean_text(d["description"], 300)
    if "email_notify" in d:
        r.email_notify = bool(d["email_notify"])
    if d.get("reset"):                  # built-in: back to the defaults of the Roles & Responsibilities matrix
        dflt = RR.defaults_of(r.code)
        require(dflt is not None, "Only built-in roles have defaults to restore.")
        diff.append({"field": "permissions", "from": ", ".join(r.permissions) or "none", "to": "defaults: " + (", ".join(dflt["permissions"]) or "none")})
        r.permissions, r.department_scope = dflt["permissions"], dflt["department_scope"]
    if "permissions" in d and not d.get("reset"):
        perms = _clean_perms(d["permissions"], r.scope, errors)
        if r.code == "ADMIN" and "administer" not in perms:
            errors["permissions"] = ["The System administrator keeps “Administer IPCM”, so somebody can always manage IPCM."]
        if not errors and perms != r.permissions:
            diff.append({"field": "permissions", "from": ", ".join(r.permissions) or "none", "to": ", ".join(perms) or "none"})
            r.permissions = perms
    if "department_scope" in d and not d.get("reset"):
        v = _clean_dept_scope(d["department_scope"], r.scope, errors)
        if not errors and v != r.department_scope:
            diff.append({"field": "department_scope", "from": r.department_scope or "none", "to": v or "none"})
            r.department_scope = v
    if "is_active" in d:
        if r.is_system and not d["is_active"] and r.code in ("ADMIN", "PD", "PCM"):
            errors["is_active"] = [f"{r.name} is needed by the workflow and cannot be switched off."]
        elif bool(d["is_active"]) != r.is_active:
            diff.append({"field": "active", "from": r.is_active, "to": bool(d["is_active"])})
            r.is_active = bool(d["is_active"])
    if errors:
        raise ValidationError(errors)
    r.save()
    if diff:
        audit(None, request.user, "ADMIN", "role", r.code, "Role restored to defaults" if d.get("reset") else "Role updated", diff)
        if any(x["field"] in ("permissions", "active", "department_scope") for x in diff):
            security.event("role_permissions_changed", request, request.user, target=r.code)
    out = _role_dict(r, _role_counts())
    out["uncovered"] = [{"code": p, "label": RR.PERM_LABEL[p]} for p in RR.uncovered()]
    return Response(out)


# ---------------------------------------------------------------- constraint departments & simulated e-mail (6.14.1)
@api_view(["GET", "PUT"])
def department_map(request):
    """Constraint column → responsible department. PUT (administrators): save, and with apply_open move the open look-ahead
    constraints still with the former department (not reassigned since) to the new one, notifying it."""
    from apps.controls.models import Constraint
    from apps.lookahead.models import CLABEL

    from . import departments as D
    require_admin(request.user)
    s = SystemSetting.get()
    if request.method == "PUT":
        m = request.data.get("map") or {}
        if not isinstance(m, dict):
            raise ValidationError({"map": "Send the departments by constraint column."})
        depts, base, now = D.departments(), D.column_map(), D.defaults()
        bad = {k: "Choose a department from the Responsible department list." for k, v in m.items() if k in now and v and D.normalize(v) not in depts}
        if bad:
            raise ValidationError(bad)
        new = {k: D.normalize(v) for k, v in m.items() if k in now and v}
        changed = {k: (base[k], new[k]) for k in new if new[k] != base[k]}
        s.department_map = {k: v for k, v in new.items() if v != now[k]}
        s.save()
        moved = 0
        if request.data.get("apply_open") and changed:
            from apps.core.services import department_team, head_office, tell
            for k, (old, nv) in changed.items():
                for c in Constraint.objects.filter(source="register", column=k, status="open", owner_party=old).select_related("project"):
                    c.owner_party, c.assigned_at = nv, timezone.now()
                    c.save(update_fields=["owner_party", "assigned_at", "updated_at"])
                    from apps.controls.services import event
                    event(c, request.user, "ADMIN", f"Department changed to {nv}", "System settings → Constraint departments",
                          [{"field": "owner_party", "label": "Responsible department", "from": old, "to": nv}])
                    tell(department_team(c.project, nv), head_office(nv), f"{c.project.code}: {c.number} assigned to {nv}", c.title, "warning", c.project,
                         f"/p/{c.project.code}/constraints-management?c={c.id}", actor=request.user)
                    moved += 1
        audit(None, request.user, "ADMIN", "settings", 1, "Constraint departments changed",
              [{"field": k, "label": CLABEL[k], "from": a, "to": b} for k, (a, b) in changed.items()], note=f"{moved} open constraint(s) moved")
        from .perf import bump
        bump()
        out = _department_map_dict()
        out["moved"] = moved
        return Response(out)
    return Response(_department_map_dict())


def _department_map_dict():
    from django.db.models import Count
    from apps.controls.models import Constraint
    from apps.lookahead.models import CKEYS, CLABEL

    from . import departments as D
    m, base = D.column_map(), D.defaults()
    open_by = {(r["column"], r["owner_party"]): r["n"] for r in Constraint.objects.filter(source="register", status="open").values("column", "owner_party").annotate(n=Count("id"))}
    cols = [{"key": k, "label": CLABEL[k], "default": base[k], "department": m[k],
             "open": sum(n for (col, _), n in open_by.items() if col == k), "open_with_department": open_by.get((k, m[k]), 0)} for k in CKEYS]
    unassigned = Constraint.objects.filter(status="open", owner_party__in=D.NO_DEPARTMENT).count()
    used = {r["owner_party"]: r["n"] for r in Constraint.objects.filter(status="open").values("owner_party").annotate(n=Count("id"))}
    return {"columns": cols, "departments": [{"name": d, "open": used.get(d, 0)} for d in D.departments()], "unassigned_open": unassigned}


@api_view(["GET"])
def email_outbox(request):
    """Administrators: the e-mails the notifications stand for — simulated while e-mail is off, sent / failed once it is on."""
    require_admin(request.user)
    qs = Notification.objects.exclude(email_status="").select_related("user", "project").order_by("-created_at", "-id")
    st = request.query_params.get("status")
    if st:
        qs = qs.filter(email_status=st)
    q = (request.query_params.get("q") or "").strip()
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(user__full_name__icontains=q) | Q(email_to__icontains=q))
    from django.db.models import Count
    counts = dict(Notification.objects.exclude(email_status="").values_list("email_status").annotate(n=Count("id")))
    rows = [{"id": n.id, "at": n.created_at, "to": n.email_to, "name": n.user.full_name, "cc": n.cc, "title": n.title, "body": n.body, "level": n.level,
             "project": n.project.code if n.project_id else "", "status": n.email_status, "status_label": n.get_email_status_display(), "note": n.email_note,
             "read": n.is_read} for n in qs[:200]]
    return Response({"results": rows, "counts": counts})


# ---------------------------------------------------------------- Departments (6.15) — Reference data → Departments
def _dept_stats():
    from django.db.models import Count
    from apps.controls.models import Constraint
    from apps.lookahead.models import CLABEL
    cmap = departments_mod.column_map()
    open_c = dict(Constraint.objects.filter(status="open").values_list("owner_party").annotate(n=Count("id")))
    site = dict(ProjectMembership.objects.filter(user__is_active=True, role__in=R.department_codes("member")).exclude(department="")
                .values_list("department").annotate(n=Count("user", distinct=True)))
    ho = {}
    for d, role, n in User.objects.filter(is_active=True, global_role__in=R.department_codes("head_office")).exclude(department="").values_list(
            "department", "global_role").annotate(n=Count("id")):
        ho.setdefault(d, {})[role] = n
    # 6.17.4 — projects where the department has open constraints but nobody to create and work on their tasks
    staffed = set(ProjectMembership.objects.filter(user__is_active=True, role__in=R.department_codes("member")).exclude(department="")
                  .values_list("project_id", "department"))
    gaps = {}
    for pid, code, d in (Constraint.objects.filter(status="open", project__is_active=True).exclude(owner_party__in=("", "Not assigned", "Multiple parties"))
                         .values_list("project_id", "project__code", "owner_party").distinct()):
        if (pid, d) not in staffed:
            gaps.setdefault(d, set()).add(code)
    return cmap, CLABEL, open_c, site, ho, gaps


def _dept_dict(v, stats):
    cmap, CLABEL, open_c, site, ho, gaps = stats
    return {"id": v.id, "no_people_on": sorted(gaps.get(v.value, ())), "name": v.value, "description": v.description, "aliases": v.aliases or [], "is_active": v.is_active, "sort": v.sort_order,
            "columns": [{"key": k, "label": CLABEL[k]} for k, d in cmap.items() if d == v.value], "open_constraints": open_c.get(v.value, 0),
            "site_people": site.get(v.value, 0), "head_office": [{"role": r, "role_label": R.label(r), "people": n} for r, n in ho.get(v.value, {}).items()]}


def _check_aliases(aliases, own_id):
    from .models import LookupValue
    if not isinstance(aliases, list):
        raise ValidationError({"aliases": ["Send the other names as a list."]})
    out = sorted({_clean_text(a, 200) for a in aliases if _clean_text(a, 200)})
    taken = {}
    for o in LookupValue.objects.filter(list__key="action_by").exclude(pk=own_id):
        taken[o.value.lower()] = o.value
        for a in o.aliases or []:
            taken[str(a).lower()] = o.value
    for a in out:                      # earlier names IPCM already maps (e.g. PM → Project Management)
        m = departments_mod.ALIASES.get(a.lower())
        if m and a.lower() not in taken:
            mine = LookupValue.objects.filter(pk=own_id).values_list("value", flat=True).first() if own_id else None
            if m != mine:
                taken[a.lower()] = m
    clash = [f"“{a}” already means {taken[a.lower()]}" for a in out if a.lower() in taken]
    if clash:
        raise ValidationError({"aliases": ["; ".join(clash)]})
    return out


@api_view(["GET", "POST"])
def departments_api(request):
    """Every department with where it is used. POST (administrators): add one."""
    from .models import LookupList, LookupValue
    lst = get_object_or_404(LookupList, key="action_by")
    if request.method == "POST":
        require_admin(request.user)
        d = request.data
        name = _clean_text(d.get("name"), 200)
        if not name:
            raise ValidationError({"name": ["Enter the department name."]})
        if departments_mod.normalize(name).lower() != name.lower() or LookupValue.objects.filter(list=lst, value__iexact=name).exists():
            raise ValidationError({"name": [f"“{name}” already exists or is another name of {departments_mod.normalize(name)}."]})
        aliases = _check_aliases(d.get("aliases") or [], None)
        v = LookupValue.objects.create(list=lst, value=name, description=_clean_text(d.get("description"), 300), aliases=aliases,
                                       sort_order=lst.values.count(), created_by=request.user)
        audit(None, request.user, "ADMIN", "department", v.pk, "Department added", [{"field": "name", "from": "", "to": name}])
        return Response(_dept_dict(v, _dept_stats()), status=201)
    stats = _dept_stats()
    rows = [_dept_dict(v, stats) for v in lst.values.order_by("sort_order", "value")]
    known = {r["name"] for r in rows}
    from apps.controls.models import Constraint
    from django.db.models import Count
    other = [{"name": n or "Not assigned", "open": c} for n, c in Constraint.objects.filter(status="open").exclude(owner_party__in=known)
             .values_list("owner_party").annotate(c=Count("id"))]
    return Response({"departments": rows, "can_edit": request.user.is_admin, "unknown_open": other,
                     "member_roles": [{"code": c, "name": R.label(c)} for c in R.department_codes("member")],
                     "head_office_roles": [{"code": c, "name": R.label(c), "heads": R.has(c, "escalate_overdue")} for c in R.department_codes("head_office")]})


@api_view(["GET", "PATCH", "DELETE"])
def department_detail(request, pk):
    from .models import LookupValue
    v = get_object_or_404(LookupValue, pk=pk, list__key="action_by")
    if request.method == "GET":
        out = _dept_dict(v, _dept_stats())
        out["people"] = (
            [{"kind": "head_office", "user_id": u.id, "name": u.full_name, "email": u.email, "role": u.global_role, "role_label": R.label(u.global_role)}
             for u in User.objects.filter(is_active=True, department=v.value, global_role__in=R.department_codes("head_office")).order_by("full_name")]
            + [{"kind": "member", "user_id": m.user_id, "name": m.user.full_name, "email": m.user.email, "role": m.role, "role_label": R.label(m.role),
                "project_id": m.project_id, "project": m.project.code}
               for m in ProjectMembership.objects.filter(user__is_active=True, department=v.value, role__in=R.department_codes("member"))
               .select_related("user", "project").order_by("project__code", "user__full_name")])
        return Response(out)
    require_admin(request.user)
    if request.method == "DELETE":
        from . import lookups as lk
        n = lk.usage("action_by").get(v.value, 0) + sum(1 for x in departments_mod.column_map().values() if x == v.value)
        if n:
            raise ValidationError(f"{v.value} is in use ({n} records or constraint columns) — switch it off instead, or rename / merge it.")
        audit(None, request.user, "ADMIN", "department", v.pk, "Department deleted", [{"field": "name", "from": v.value, "to": ""}])
        v.delete()
        return Response(status=204)
    d, diff = request.data, []
    if "name" in d:
        new = _clean_text(d["name"], 200)
        if not new:
            raise ValidationError({"name": ["Enter the department name."]})
        if new != v.value:
            from . import lookups as lk
            old = v.value
            n, merged = lk.rename(v, new)
            audit(None, request.user, "ADMIN", "department", pk, "Department merged" if merged else "Department renamed",
                  [{"field": "name", "from": old, "to": new}], f"{n} records updated")
            if merged:
                t = LookupValue.objects.get(list__key="action_by", value=new)
                from .perf import bump
                bump()
                return Response({**_dept_dict(t, _dept_stats()), "updated": n, "merged": True})
            v.refresh_from_db()
            diff.append({"field": "name", "from": old, "to": new, "updated": n})
    if "aliases" in d:
        a = _check_aliases(d["aliases"], v.pk)
        if a != (v.aliases or []):
            diff.append({"field": "aliases", "from": ", ".join(v.aliases or []), "to": ", ".join(a)})
            v.aliases = a
    if "description" in d:
        v.description = _clean_text(d["description"], 300)
    if "is_active" in d and bool(d["is_active"]) != v.is_active:
        diff.append({"field": "active", "from": v.is_active, "to": bool(d["is_active"])})
        v.is_active = bool(d["is_active"])
    v.save()
    if diff:
        audit(None, request.user, "ADMIN", "department", pk, "Department updated", diff)
    from .perf import bump
    bump()
    return Response({**_dept_dict(v, _dept_stats()), "updated": sum(x.get("updated", 0) for x in diff)})


@api_view(["POST"])
def departments_reorder(request):
    from .models import LookupValue
    require_admin(request.user)
    ids = [int(i) for i in request.data.get("ids") or [] if str(i).isdigit()]
    for i, pk in enumerate(ids):
        LookupValue.objects.filter(list__key="action_by", pk=pk).update(sort_order=i)
    departments_mod.invalidate()
    return Response({"ok": True})
