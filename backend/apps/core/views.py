from decimal import Decimal
import datetime as dt
import os

from django.db import IntegrityError, transaction
from django.db.models import Count, F, Q, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view, parser_classes
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from apps.accounts.models import ProjectMembership, User
from apps.lookahead import services as la
from apps.lookahead.models import ACTIVITY_STATUSES, CONSTRAINT_COLUMNS, HORIZONS, IMPORTED_FIELDS, MANUAL_FIELDS, AcceptanceCase, Activity

from . import lookups as lk
from .access import (constraint_q, sched_q, shown, shown_schedules, GLOBAL_ROLES, PERMISSION_MATRIX, PROJECT_ROLES, ROLE_LABELS, STEP_ROLE, accessible_projects, scoped_projects, can_import_lookahead, can_import_plan,
                     is_portfolio, project_and_role, require, require_admin, role_on, scope)
from django.core.exceptions import ValidationError as DjangoValidationError

from apps.accounts import security

from . import datarules
from .currency import CURRENCIES, money_m
from .excel import open_workbook, to_date, to_dec
from .models import MONEY_SCALES, SCHEDULE_VIEWS, ImportBatch, LookupList, LookupValue, Notification, Project, SystemSetting
from .pagination import StandardPagination
from .services import audit, notify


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
            "import_skip_hidden_sheets": s.import_skip_hidden_sheets, "import_skip_hidden_columns": s.import_skip_hidden_columns}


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
def meta(request):
    lists = {}
    for l in LookupList.objects.prefetch_related("values"):
        lists[l.key] = {"label": l.label, "group": l.group, "locked": l.locked,
                        "values": [{"value": v.value, "description": v.description, "classification": v.classification}
                                   for v in l.values.all() if v.is_active]}
    return Response({
        "lookups": lists, "settings": settings_dict(SystemSetting.get()), "data_rules": datarules.all_rules(), "roles": ROLE_LABELS, "project_roles": PROJECT_ROLES,
        "global_roles": GLOBAL_ROLES, "permissions": PERMISSION_MATRIX, "horizons": HORIZONS,
        "fields": {"imported": {k: {"label": v[0], "type": v[2]} for k, v in IMPORTED_FIELDS.items()},
                   "manual": {k: {"label": v[0], "lookup": v[1], "type": v[2]} for k, v in MANUAL_FIELDS.items()}},
        "constraint_columns": [{"key": k, "label": l, "party": o} for k, l, o in CONSTRAINT_COLUMNS],
        "activity_statuses": ACTIVITY_STATUSES,
        "wbs": _wbs_meta(scoped_projects(request)),
        "today": timezone.localdate().isoformat(),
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
        "last_import": _last_import(p),
        **_control_stats(p),
    }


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
           "role": role_on(user, p),
           "pd": [{"id": m.user_id, "name": m.user.full_name} for m in mem if m.role == "PD"],
           "pcm": [{"id": m.user_id, "name": m.user.full_name} for m in mem if m.role == "PCM"],
           "team_size": len(mem)}
    if stats:
        out["stats"] = project_stats(p)
    return out


@api_view(["GET", "POST"])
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
        notify(User.objects.filter(pk__in=[x for x in (pd_id, pcm_id) if x]), f"You were added to {p.code}", p.name, "info", p, f"/p/{p.code}/register")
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
    require(role == "PD" or request.user.is_admin, "Only the Project Director can unlock the import.")
    p.import_locked = False
    p.save(update_fields=["import_locked"])
    audit(p, request.user, role, "project", p.pk, "Look-ahead import unlocked for PCM")
    notify(User.objects.filter(memberships__project=p, memberships__role="PCM"), f"{p.code}: look-ahead import unlocked", "You may import the look-ahead again.", "info", p, "/imports")
    return Response(project_dict(p, request.user))


@api_view(["GET", "POST"])
def project_team(request, project_id):
    p = get_object_or_404(Project, pk=project_id)
    if request.method == "POST":
        require_admin(request.user)
        user = get_object_or_404(User, pk=request.data.get("user_id"))
        role = request.data.get("role")
        if role not in PROJECT_ROLES:
            raise ValidationError("Unknown role")
        moved = []
        with transaction.atomic():
            if role == "PD":
                for m in ProjectMembership.objects.filter(project=p, role="PD").exclude(user=user):
                    m.role = "VIEW"
                    m.save()
                    moved.append(m.user.full_name)
            ProjectMembership.objects.update_or_create(project=p, user=user, defaults={"role": role})
        audit(p, request.user, "ADMIN", "team", user.pk, f"Role set to {role}", note=f"Moved to viewer: {', '.join(moved)}" if moved else "")
        notify([user], f"You are now {ROLE_LABELS[role]} on {p.code}", p.name, "info", p, "/")
        return Response({"moved_to_viewer": moved})
    if not request.user.is_admin:
        project_and_role(request, project_id)
    mem = p.memberships.select_related("user").order_by("role", "user__full_name")
    order = {r: i for i, r in enumerate(PROJECT_ROLES)}
    return Response(sorted([{"user_id": m.user_id, "name": m.user.full_name, "email": m.user.email, "job_title": m.user.job_title, "role": m.role,
                             "active": m.user.is_active} for m in mem], key=lambda x: (order[x["role"]], x["name"])))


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
            "global_role": u.global_role, "is_active": u.is_active, "last_login": u.last_login,
            "locked": bool(u.locked_until and u.locked_until > timezone.now()),
            "memberships": [{"project_id": m.project_id, "code": m.project.code, "role": m.role} for m in u.memberships.all()]}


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
                 global_role=d.get("global_role", "") if d.get("global_role", "") in GLOBAL_ROLES else "")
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
    o = p.get("ordering") or "full_name"
    qs = qs.distinct().order_by(o if o.lstrip("-") in USER_SORTABLE else "full_name")
    pager = StandardPagination()
    page = pager.paginate_queryset(qs, request)
    resp = pager.get_paginated_response([user_dict(u) for u in page])
    resp.data["summary"] = {
        "total": User.objects.count(), "active": User.objects.filter(is_active=True).count(),
        "pd": ProjectMembership.objects.filter(role="PD").count(), "pcm": ProjectMembership.objects.filter(role="PCM").count(),
        "executives": User.objects.filter(global_role__in=["VP", "CEO", "BOARD", "HQ"]).count(),
        "projects_without_pd": Project.objects.filter(is_active=True).exclude(memberships__role="PD").count(),
        "projects_without_pcm": Project.objects.filter(is_active=True).exclude(memberships__role="PCM").count(),
    }
    return resp


def _set_memberships(u, rows):
    with transaction.atomic():
        keep = set()
        for r in rows or []:
            pid, role = r.get("project_id"), r.get("role")
            if not pid or role not in PROJECT_ROLES:
                continue
            keep.add(int(pid))
            if role == "PD":
                ProjectMembership.objects.filter(project_id=pid, role="PD").exclude(user=u).update(role="VIEW")
            ProjectMembership.objects.update_or_create(user=u, project_id=pid, defaults={"role": role})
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
            new_role = d["global_role"] if d["global_role"] in GLOBAL_ROLES else ""
            if u.pk == request.user.pk and u.global_role == "ADMIN" and new_role != "ADMIN" and not u.is_superuser:
                raise ValidationError("You cannot remove your own administrator role.")
            if new_role != u.global_role:
                security.event("role_changed", request, request.user, target=u.email, role_from=u.global_role or "-", role_to=new_role or "-")
            u.global_role = new_role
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
                  "critical_limit": ("Critical float limit", -365, 365), "week_start_day": ("Week start day", 0, 6)}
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
        for k in ("allow_team_add_values", "require_action_dates", "block_no_issue_constraints", "lock_master_after_import",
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
def inbox(request):
    u = request.user
    out = {"register": [], "cost_reduction": [], "decisions": [], "not_escalated": [], "returned": [], "drafts": [], "my_constraints": [],
           "escalated": []}
    from apps.controls.models import OPEN_STATES, Constraint
    from apps.controls.services import c_dict
    scope = scoped_projects(request)
    for c in Constraint.objects.filter(owner_user=u, project__in=scope, status="open").select_related("project", "owner_user")[:50]:
        if c.schedule and c.schedule not in shown_schedules(c.project):
            continue
        out["my_constraints"].append(c_dict(c))
    for p in scope:
        r = role_on(u, p)
        if r == "PD":
            n = shown(p, Activity).filter(approval="submitted").count()
            if n:
                out["register"].append({"project": p.code, "project_id": p.id, "count": n})
            for c in p.cases.filter(sched_q(p)).filter(step="cr"):
                out["cost_reduction"].append({"project": p.code, "project_id": p.id, "id": c.id, "number": c.number, "party": c.party,
                                              "value": float(c.value_to_accept), "risk": c.risk, "since": c.step_since})
            ne = la.not_escalated(p, "v4m")
            if ne:
                out["not_escalated"].append({"project": p.code, "project_id": p.id, "count": len(ne), "value": float(sum(a.v4m for a in ne))})
        if r in ("VP", "CEO"):
            lvl = 2 if r == "VP" else 3
            for c in p.constraints.filter(constraint_q(p)).filter(status__in=OPEN_STATES, escalation=lvl).select_related("project", "owner_user"):
                out["escalated"].append(c_dict(c))
        if r == "PCM":
            for state, key in (("returned", "returned"), ("draft", "drafts")):
                n = shown(p, Activity).filter(approval=state).count()
                if n:
                    out[key].append({"project": p.code, "project_id": p.id, "count": n})
        if r in STEP_ROLE.values():
            step = {v: k for k, v in STEP_ROLE.items()}[r]
            for c in p.cases.filter(sched_q(p)).filter(step=step):
                out["decisions"].append({"project": p.code, "project_id": p.id, "id": c.id, "number": c.number, "party": c.party,
                                         "value": float(c.value_to_accept), "risk": c.risk, "since": c.step_since, "horizon": HORIZONS[c.horizon]})
    out["total"] = (sum(x["count"] for x in out["register"]) + len(out["cost_reduction"]) + len(out["decisions"])
                    + sum(x["count"] for x in out["returned"]) + len(out["my_constraints"]) + len(out["escalated"]))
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
    pager = StandardPagination()
    page = pager.paginate_queryset(qs, request)
    resp = pager.get_paginated_response([{"id": n.id, "level": n.level, "title": n.title, "body": n.body, "link": n.link, "is_read": n.is_read,
                                          "project": n.project.code if n.project else None, "at": n.created_at} for n in page])
    resp.data["unread"] = base.filter(is_read=False).count()
    return resp


@api_view(["GET"])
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
        if r in ("PD", "PCM", "VP", "CEO", "BOARD", "HQ", "ADMIN"):
            for c in p.cases.filter(sched_q(p)).exclude(step="done").filter(step_since__lt=stale):
                if r in ("PD", "ADMIN", "HQ") or STEP_ROLE.get(c.step) == r:
                    add("danger", p, f"{c.number} waiting more than {s.case_stale_days} days", f"{c.party} · {la.case_label(c)}", f"/p/{p.code}/cases/{c.id}")
        if r in ("PD", "PCM"):
            ne = la.not_escalated(p, "v4m")
            if ne and r == "PD":
                add("danger", p, f"{len(ne)} uncontrolled activities not submitted for acceptance", f"{money_m(sum(a.v4m for a in ne))} (4-months value)", f"/p/{p.code}/cases")
            n = shown(p, Activity).filter(Q(status="") & Q(in_4w=True)).count()
            if n:
                add("warning", p, f"{n} activities in the 4-week window have no readiness", "Enter readiness before the weekly review", f"/p/{p.code}/summary/4w?flag=need#activities")
            iss = shown(p, Activity).filter(Q(in_4w=True) | Q(in_4m=True), status="No Issue").filter(
                Q(c_sub=True) | Q(c_mat=True) | Q(c_design=True) | Q(c_permits=True) | Q(c_site=True) | Q(c_manpower=True) | Q(c_plant=True) | Q(c_hse=True) | Q(c_quality=True) | Q(c_commercial=True)).count()
            if iss:
                add("danger", p, f"{iss} data validation issue{'s' if iss > 1 else ''} — No Issue with constraints selected", "Clear the constraints or correct the readiness", f"/p/{p.code}/summary/4m?flag=issue#activities")
        if r in ("PD", "PCM", "ENG", "PROC", "VP", "CEO", "HQ"):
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
            if r in ("PD", "PCM"):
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
def portfolio(request):
    ps = list(scoped_projects(request).select_related("locked_by"))
    rows = [project_dict(p, request.user, True) for p in ps]
    tot = {k: sum(r["stats"][k] for r in rows) for k in ("activities", "v4w", "v4m", "uncontrolled_4m", "awaiting_pd", "cases_open",
                                                       "c_open", "c_overdue", "c_critical", "critical_acts")}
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
        mine = [m.project_id for m in u.memberships.filter(role__in=("PD", "PCM"))]
        require(bool(mine), "The audit trail is available to administrators and to Project Directors and PCMs.")
        qs = qs.filter(project_id__in=mine)
    elif not u.is_admin:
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
