"""Project controls — Constraint Register, lifecycle, synchronisation and KPIs.

Constraint lifecycle: Identify → Register → Assign → Close. Two states: Open (default) and Closed — no cancelling;
a closed constraint can be reopened by the PD or PCM.

What is registered automatically — only what the Excel files state:
  * look-ahead — one constraint per constraint of the sheet (Subcontractor (Procurement) … Contractual & Commercial) and
      schedule, holding every Controlled / Uncontrolled activity of the current 4-week or 4-month plan that has it ticked,
      each with that constraint's own remarks (“Remarks for …”) and action date (“Action date for …”). The general Remarks and Action Date
      columns of the file are not used. Required clearance = the earliest action date of its open activities.
  * manual — raised by the team and linked to at least one activity (more can be linked by hand with “Link activities”).
"""
import datetime as dt
import re
from collections import Counter, defaultdict
from decimal import Decimal

from django.db import transaction
from django.db.models import F as models_F, Max, Q
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.core.access import can, constraint_q, is_portfolio, sched_q, scope, shown
from apps.core.models import SystemSetting
from apps.core.services import ensure_lookup_values, global_users, notify, team

from .models import OPEN_STATES, Constraint, ConstraintEvent

DIRECT_CLOSE_MSG = ("Constraints are not closed directly. The responsible department completes the constraint's tasks in the Clearance Task "
                    "Register; the closure request then goes to the PCM, whose confirmation closes it and releases its work.")
LIFECYCLE = [("identify", "Identify"), ("register", "Register"), ("assign", "Assign"), ("close", "Close")]
PRIORITIES = ["Low", "Medium", "High", "Critical"]
def can_edit(role):
    """Raise / update constraints, link activities, comment (permission edit_constraints)."""
    from apps.core.access import can
    return role == "*" or can(role, "edit_constraints")


def can_edit_c(c, user, role):
    """Raise / update / link on this constraint: a Site Department member only on its own department's constraints."""
    if not can_edit(role):
        return False
    if can(role, "request_closure") and not can_manage(role):
        from apps.core.access import department_of
        d = department_of(user, c.project, role)
        return bool(d) and d == c.owner_party
    return True


def can_comment(c, user, role):
    """Comments: whoever may edit; the Head Office Focal Point / Head of Department on their department's constraints (follow-up)."""
    if can_edit(role) or can_manage(role):
        return True
    return can(role, "follow_up_department") and bool(user.department) and user.department == c.owner_party


def can_manage(role):
    """Assign, escalate, close / reopen, synchronise, CPM logic (permission manage_constraints)."""
    from apps.core.access import can
    return role == "*" or can(role, "manage_constraints")
ESC_LABEL = dict(Constraint.ESCALATION)


def today():
    return timezone.localdate()


def saturday(d):
    return d - dt.timedelta(days=(d.weekday() - 5) % 7)


from apps.lookahead.models import CKEYS, CLABEL, COWNER

AREAS = list(dict.fromkeys(COWNER[k] for k in CKEYS))   # Procurement, Engineering, Interface, PM, HSE, Quality, Contractual & Commercial
NO_AREA = "No constraint selected"
TYPES = ["Controlled", "Uncontrolled", "Manual"]


def types_shown():
    return TYPES


def readiness_items(a):
    """Ticked constraints of an activity, with the party the column names and its own remarks and action date."""
    return [{"area": COWNER[k], "item": CLABEL[k], "key": k, "date": getattr(a, f"d_{k}").isoformat() if getattr(a, f"d_{k}") else None,
             "remarks": getattr(a, f"r_{k}", "") or ""}
            for k in CKEYS if getattr(a, f"c_{k}")]


def ctype(c):
    """Register type used for the split: Controlled / Uncontrolled (look-ahead) or Manual."""
    if c.source == "register":
        return c.control or "Controlled"
    return "Manual"


def priority_for(value, due=None):
    st = SystemSetting.get()
    i = 3 if value >= st.risk_critical else 2 if value >= st.risk_high else 1 if value >= st.risk_medium else 0
    if due and due < today():
        i = min(3, i + 1)
    return PRIORITIES[i]


def next_number(project):
    last = project.constraints.order_by("-id").values_list("number", flat=True).first()
    n = int(re.sub(r"\D", "", last) or 0) + 1 if last else 1
    while project.constraints.filter(number=f"C-{n:04d}").exists():
        n += 1
    return f"C-{n:04d}"


def event(c, user, role, action, note="", changes=None, central=True):
    ConstraintEvent.objects.create(constraint=c, user=user, role=role or "", action=action, note=note or "", changes=changes or [])
    if central and user is not None:   # people's actions also go to the central audit trail (system re-syncs stay in the constraint's own history)
        from apps.core.services import audit
        audit(c.project, user, role, "constraint", getattr(c, "number", "") or c.pk, action, changes, note)


def stage(c):
    """Where the constraint is in Identify → Register → Assign → Close."""
    if c.status == "closed":
        return "done"
    if (c.owner_party or c.owner_user_id) and c.required_by:
        return "close"
    return "assign" if c.category and c.required_by else "register"


def _need_and_required(project, starts, action_dates, buffer):
    floor = project.first_week or today()
    starts = [s for s in starts if s]
    need = max(min(starts), floor) if starts else None
    ad = [d for d in action_dates if d]
    req = min(ad) if ad else (need - dt.timedelta(days=buffer) if need else None)
    return need, req


# ---------------------------------------------------------------- synchronisation from the look-ahead
NONE_COL = "none"     # Controlled / Uncontrolled activity with no constraint ticked


def remarks_key(text):
    """Remarks are grouped when they read the same — case, spacing and line breaks ignored."""
    return " ".join((text or "").split()).casefold()


def _clean(text):
    return " ".join((text or "").split())


def column_label(k):
    return CLABEL.get(k, "No constraint selected") if k else "Raised by the team"


def _scope_q(st):
    return {"both": Q(in_4w=True) | Q(in_4m=True), "4w": Q(in_4w=True), "4m": Q(in_4m=True)}[st.register_scope]


def _wanted(a, st, project):
    """(constraint key, its remarks, its action date, date source) for each constraint an active activity carries —
    only the constraint's own “Remarks for …” and “Action date for …” columns are read (the general Remarks and
    Action Date columns of the file are not used). A constraint without its own action date has none."""
    ticked = [k for k in CKEYS if getattr(a, f"c_{k}")]
    cols = [(k, _clean(getattr(a, f"r_{k}", ""))) for k in ticked] or [(NONE_COL, "")]
    out = []
    for k, rem in cols:
        d = getattr(a, f"d_{k}", None) if k != NONE_COL else None
        out.append((k, rem, d, "column" if d else ""))
    return out


KEY_PREFIX = "cst|"


def _key(a, k, rem=None):
    """A constraint is one constraint of the look-ahead (per schedule): constraint → activities. Each activity keeps
    that constraint's own remarks and action date."""
    return f"{KEY_PREFIX}{a.schedule}|{k}"


def is_old_key(key):
    """Keys of 6.1–6.6 (grouped by remarks, or older)."""
    return not key.startswith(KEY_PREFIX)


def _title(k, rem=None):
    return "No constraint selected" if k == NONE_COL else column_label(k)


def line_remarks(l):
    """The constraint's own remarks for this activity (“Remarks for …”), read from the activity."""
    k = l.constraint.column
    return _clean(getattr(l.activity, f"r_{k}", "")) if k in CKEYS else ""


def _release(line, a):
    line.released_v4w, line.released_v4m = a.v4w or 0, a.v4m or 0


def close_line(line, how, on=None, user=None, evidence=""):
    line.status, line.closed_on, line.closed_how, line.closed_by, line.evidence = "closed", on or today(), how, user, evidence[:4000]
    _release(line, line.activity)


def open_line(line):
    line.status, line.closed_on, line.closed_how, line.closed_by, line.evidence = "open", None, "", None, ""
    line.released_v4w = line.released_v4m = 0


LINE_FIELDS = ["status", "closed_on", "closed_how", "closed_by", "evidence", "released_v4w", "released_v4m", "action_date", "date_source"]


def roll_up(c, user=None, role="", lines=None):
    """Constraint state from its lines: open while one line is open; closed (cleared on the last line's date) when none is.
    Exposure = amount of the activities still held; required clearance = earliest action date of the open lines."""
    lines = list(lines if lines is not None else c.lines.select_related("activity"))
    if not lines:
        return
    opn = [l for l in lines if l.is_open]
    act = opn or lines
    ch = []

    def put(f, v):
        if getattr(c, f) != v:
            setattr(c, f, v)
            ch.append(f)
    put("v4w", sum((l.activity.v4w or 0 for l in opn), Decimal(0)))
    put("v4m", sum((l.activity.v4m or 0 for l in opn), Decimal(0)))
    need, _ = _need_and_required(c.project, [l.activity.start for l in act], [], 0)
    put("need_date", need)
    if not c.required_manual:
        ds = [l.action_date for l in act if l.action_date]
        put("required_by", min(ds) if ds else None)
        put("required_source", "action" if ds else "")
    if c.source == "register":
        put("control", "Uncontrolled" if any(l.activity.status == "Uncontrolled" for l in act) else "Controlled")
        put("description", "; ".join(sorted({l.activity.activity_id for l in act}))[:4000])
    if opn and c.status == "closed":
        c.status, c.status_since, c.actual_date, c.verified_by, c.verified_at = "open", timezone.now(), None, None, None
        ch.append("status")
        event(c, user, role, "Reopened", "An activity is held by this constraint again.", central=False)
    elif not opn and c.status == "open":
        last = max(lines, key=lambda l: (l.closed_on or dt.date.min, l.id))
        c.status, c.status_since, c.actual_date = "closed", timezone.now(), last.closed_on or today()
        if last.closed_how == "person":
            c.verified_by, c.verified_at, c.evidence = last.closed_by, timezone.now(), last.evidence or c.evidence
        ch.append("status")
        event(c, user, role, "Closed — last activity cleared", f"{last.activity.activity_id} was the last open activity "
              f"({dict(type(last).CLOSED_BY).get(last.closed_how, '').lower()}).", central=False)
    if ch:
        c.save()


def sync_register(project, user=None, role="", identified=None, _rebuilding=False):
    """Look-ahead constraints: one per constraint and schedule (activities with no constraint ticked: “No constraint selected”),
    each holding one line per Controlled / Uncontrolled activity of the current plans that carries it.
    Lines no longer shown by the look-ahead close at source (and reopen if shown again); lines closed by a person, or with
    their constraint, stay closed."""
    if is_portfolio(project):
        return {}
    if not _rebuilding and project.constraints.filter(source="register").exclude(source_key__startswith=KEY_PREFIX).exists():
        return rebuild_keys(project)[0]
    from .models import ConstraintLine
    st = SystemSetting.get()
    ident = identified or today()
    acts = list(project.activities.filter(_scope_q(st), status__in=("Controlled", "Uncontrolled")).exclude(activity_status="Completed"))
    want = {}
    for a in acts:
        for k, rem, d, src in _wanted(a, st, project):
            g = want.setdefault(_key(a, k, rem), {"col": k, "forms": Counter(), "schedule": a.schedule, "acts": {}})
            g["forms"][rem] += 1
            g["acts"][a.id] = (a, d, src)
    existing = {c.source_key: c for c in project.constraints.filter(source="register")}
    by_c = defaultdict(dict)
    for l in ConstraintLine.objects.filter(constraint__project=project, constraint__source="register").select_related("activity"):
        by_c[l.constraint_id][l.activity_id] = l
    last = project.constraints.order_by("-id").values_list("number", flat=True).first()
    seq = [int(re.sub(r"\D", "", last) or 0) if last else 0]
    used = set(project.constraints.values_list("number", flat=True))

    def number():
        while True:
            seq[0] += 1
            n = f"C-{seq[0]:04d}"
            if n not in used:
                used.add(n)
                return n
    stats = Counter()
    released = []
    with transaction.atomic():
        for key, g in want.items():
            k, rem = g["col"], g["forms"].most_common(1)[0][0]
            c = existing.get(key)
            meta = dict(title=_title(k, rem), column=k if k != NONE_COL else NONE_COL, schedule=g["schedule"],
                        category=COWNER[k] if k in COWNER else NO_AREA,
                        categories=[{"area": COWNER[k], "item": CLABEL[k], "key": k}] if k in COWNER else [])
            if c is None:
                from apps.core.departments import for_column
                from apps.lookahead.services import party_of
                party = for_column(k) if k in COWNER else party_of([], next(iter(g["acts"].values()))[0].action_by)
                c = Constraint(project=project, number=number(), source="register", source_key=key, date_identified=ident, created_by=user,
                               owner_party=party, control="Controlled", assigned_at=timezone.now(), **meta)
                c.save()
                event(c, user, role, "Identified & registered", "From the look-ahead register", central=False)
                stats["created"] += 1
            else:
                ch = [f for f, v in meta.items() if getattr(c, f) != v]
                for f in ch:
                    setattr(c, f, meta[f])
                if ch:
                    c.save(update_fields=ch + ["updated_at"])
            cur = by_c.get(c.id, {})
            new_lines, upd, reopened = [], [], 0
            for aid, (a, d, src) in g["acts"].items():
                l = cur.get(aid)
                if l is None:
                    new_lines.append(ConstraintLine(constraint=c, activity=a, action_date=d, date_source=src, identified=ident))
                    continue
                dirty = (l.action_date, l.date_source) != (d, src)
                l.action_date, l.date_source, l.activity = d, src, a
                if l.status == "closed" and l.closed_how == "source":
                    open_line(l)
                    reopened += 1
                    dirty = True
                if dirty:
                    upd.append(l)
            gone = [l for aid, l in cur.items() if aid not in g["acts"] and l.is_open]
            for l in gone:
                close_line(l, "source")
                upd.append(l)
            if new_lines:
                ConstraintLine.objects.bulk_create(new_lines)
                c.activities.add(*[l.activity for l in new_lines])
                stats["lines"] += len(new_lines)
            if upd:
                ConstraintLine.objects.bulk_update(upd, LINE_FIELDS)
            if gone:
                event(c, user, role, "Activities cleared in the look-ahead", ", ".join(l.activity.activity_id for l in gone)[:4000], central=False)
                stats["lines_closed"] += len(gone)
                released += gone
            if reopened:
                stats["lines_reopened"] += reopened
            roll_up(c, user, role, list(cur.values()) + new_lines)      # amounts follow the latest approved values
        for key, c in existing.items():
            if key in want:
                continue
            cur = list(by_c.get(c.id, {}).values())
            gone = [l for l in cur if l.is_open]
            for l in gone:
                close_line(l, "source")
            if gone:
                ConstraintLine.objects.bulk_update(gone, LINE_FIELDS)
                event(c, user, role, "Activities cleared in the look-ahead", ", ".join(l.activity.activity_id for l in gone)[:4000], central=False)
                stats["lines_closed"] += len(gone)
                released += gone
            roll_up(c, user, role, cur)
    if released and user is not None:          # a person's import, approval or update cleared work: revenue release
        from . import workflow as wf
        wf.revenue_release_sync(project, released, user)
    stats["closed"] = sum(1 for c in project.constraints.filter(source="register", status="closed"))
    return {"activities": len(acts), "constraints": len(want), **stats}


def rebuild_keys(project):
    """Upgrade from 6.1–6.6: rebuild the look-ahead constraints one per constraint (and schedule), carrying over every
    activity closed by a person or with its constraint (same date, person, evidence, released amount). The work done on the
    former constraints is kept where they agree (responsible party, owner, priority, escalation, notes, forecast), and the
    new constraint keeps the C-number of the earliest of them."""
    from .models import ConstraintLine
    old = project.constraints.filter(source="register")
    kept, work = {}, defaultdict(list)
    for l in ConstraintLine.objects.filter(constraint__in=old, status="closed").exclude(closed_how="source").select_related("constraint"):
        kept[(l.activity_id, l.constraint.column)] = l
    for c in old.order_by("id"):
        work[(c.schedule, c.column)].append(c)
    carry = ["owner_party", "owner_user_id", "priority", "critical", "escalation", "impact", "conclusion", "package", "forecast_date"]
    with transaction.atomic():
        snapshot = {k: [{f: getattr(c, f) for f in carry + ["required_by", "required_manual", "number"]} for c in v] for k, v in work.items()}
        old.delete()
        r = sync_register(project, _rebuilding=True)
        moved = 0
        for c in project.constraints.filter(source="register"):
            olds = snapshot.get((c.schedule, c.column), [])
            if olds:
                for f in carry:
                    vals = {repr(o[f]) for o in olds}
                    if len(vals) == 1:                       # all former constraints agree: keep it
                        setattr(c, f, olds[0][f])
                if olds[0]["number"] != c.number and not project.constraints.filter(number=olds[0]["number"]).exists():
                    c.number = olds[0]["number"]
                manual = [o["required_by"] for o in olds if o["required_manual"] and o["required_by"]]
                if len(olds) == 1 and manual:
                    c.required_by, c.required_manual = manual[0], True
                c.save()
            ls = list(c.lines.select_related("activity"))
            upd = []
            for l in ls:
                k = kept.get((l.activity_id, c.column))
                if k and l.is_open:
                    l.status, l.closed_on, l.closed_how, l.closed_by_id, l.evidence = "closed", k.closed_on, k.closed_how, k.closed_by_id, k.evidence
                    l.released_v4w, l.released_v4m = k.released_v4w, k.released_v4m
                    upd.append(l)
            if upd:
                ConstraintLine.objects.bulk_update(upd, LINE_FIELDS)
                moved += len(upd)
                roll_up(c, lines=ls)
    return r, moved


def still_shown(line):
    """Whether the look-ahead still shows this activity under this constraint (register constraints)."""
    c, a = line.constraint, line.activity
    if c.source != "register":
        return True
    st = SystemSetting.get()
    if a.status not in ("Controlled", "Uncontrolled") or a.activity_status == "Completed":
        return False
    if not ((st.register_scope in ("both", "4w") and a.in_4w) or (st.register_scope in ("both", "4m") and a.in_4m)):
        return False
    return any(_key(a, k, rem) == c.source_key for k, rem, _, _ in _wanted(a, st, c.project))


def _refresh_exposure(c):
    roll_up(c)


def sync_all(project, user=None, role="", identified=None):
    return {"register": sync_register(project, user, role, identified)}


# ---------------------------------------------------------------- serialisation
def _d(v):
    return v.isoformat() if v else None


def c_dict(c, full=False):
    t = today()
    overdue = c.is_open and c.required_by and c.required_by < t
    out = {"id": c.id, "project": {"id": c.project_id, "code": c.project.code}, "number": c.number, "title": c.title, "category": c.category,
           "control": c.control, "source": c.source, "source_label": dict(Constraint.SOURCES)[c.source], "owner_party": c.owner_party,
           "owner_user": {"id": c.owner_user_id, "name": c.owner_user.full_name} if c.owner_user_id else None, "conclusion": c.conclusion,
           "package": c.package, "date_identified": _d(c.date_identified), "need_date": _d(c.need_date), "required_by": _d(c.required_by),
           "forecast_date": _d(c.forecast_date), "actual_date": _d(c.actual_date), "status": c.status, "status_label": dict(Constraint.STATUS)[c.status],
           "priority": c.priority, "critical": c.critical, "escalation": c.escalation, "escalation_label": ESC_LABEL[c.escalation],
           "v4w": float(c.v4w), "v4m": float(c.v4m), "stage": stage(c), "overdue": bool(overdue), "type": ctype(c),
           "categories": c.categories or [], "required_source": c.required_source,
           "ref": "",
           "days_overdue": (t - c.required_by).days if overdue else 0, "age": ((c.actual_date or t) - c.date_identified).days,
           "forecast_late": bool(c.is_open and c.forecast_date and c.required_by and c.forecast_date > c.required_by),
           "schedule": c.schedule, "horizon": "4W" if any(a.in_4w for a in c.activities.all()) else "4M" if any(a.in_4m for a in c.activities.all()) else "",
           "links": {"activities": getattr(c, "_n_act", None)}, "column": c.column, "column_label": column_label(c.column) if c.source == "register" else "Raised by the team",
           "lines_open": getattr(c, "_n_open", None), "lines_closed": getattr(c, "_n_closed", None),
           "status_since": c.status_since}
    if full:
        out.update({"description": c.description, "impact": c.impact, "evidence": c.evidence, "required_manual": c.required_manual,
                    "verified_by": c.verified_by.full_name if c.verified_by_id else None, "verified_at": c.verified_at,
                    "created_by": c.created_by.full_name if c.created_by_id else "System (synchronised)", "created_at": c.created_at,
                    "events": [{"at": e.created_at, "user": e.user.full_name if e.user_id else "System", "role": e.role, "action": e.action,
                                "note": e.note, "changes": e.changes} for e in c.events.select_related("user")[:100]]})
    return out


def line_dict(l, t=None):
    """One activity held by a constraint."""
    a, t = l.activity, t or today()
    overdue = l.is_open and l.action_date and l.action_date < t
    return {"line": l.id, "id": a.id, "activity_id": a.activity_id, "name": a.name, "status": a.status, "readiness": a.status, "start": _d(a.start), "finish": _d(a.finish),
            "v4w": float(a.v4w), "v4m": float(a.v4m), "critical": a.critical, "critical_value": a.critical_value, "activity_status": a.activity_status,
            "in_4w": a.in_4w, "in_4m": a.in_4m, "approval": a.approval, "schedule": a.schedule, "remarks": line_remarks(l),
            "line_status": l.status, "action_date": _d(l.action_date), "date_source": l.date_source, "identified": _d(l.identified),
            "closed_on": _d(l.closed_on), "closed_how": l.closed_how, "closed_how_label": dict(type(l).CLOSED_BY).get(l.closed_how, ""),
            "closed_by": l.closed_by.full_name if l.closed_by_id else None, "evidence": l.evidence,
            "released_v4w": float(l.released_v4w), "released_v4m": float(l.released_v4m),
            # revenue amount = budgeted total cost of the activity: its current value while held, the value released when closed
            "revenue_v4w": float(l.released_v4w if l.status == "closed" else a.v4w or 0), "revenue_v4m": float(l.released_v4m if l.status == "closed" else a.v4m or 0),
            "overdue": bool(overdue), "days_overdue": (t - l.action_date).days if overdue else 0,
            # actual vs planned clearance: closed on − action date (≤ 0 on time); None while open or without an action date
            "closed_vs_plan": (l.closed_on - l.action_date).days if l.status == "closed" and l.closed_on and l.action_date else None}


def queryset(project, params, user=None):
    from django.db.models import Count
    qs = Constraint.objects.filter(**scope(project)).filter(constraint_q(project)).select_related("project", "owner_user").annotate(
        _n_act=Count("lines", distinct=True), _n_open=Count("lines", filter=Q(lines__status="open"), distinct=True),
        _n_closed=Count("lines", filter=Q(lines__status="closed"), distinct=True))
    t = today()
    q = (params.get("q") or "").strip()
    if q:
        qs = qs.filter(Q(number__icontains=q) | Q(title__icontains=q) | Q(conclusion__icontains=q) | Q(owner_party__icontains=q) | Q(package__icontains=q)
                       | Q(activities__activity_id__icontains=q)).distinct()
    if params.get("schedule") in ("int", "ext"):
        qs = qs.filter(schedule=params["schedule"])
    st = params.get("status")
    if st == "active":
        qs = qs.filter(status__in=OPEN_STATES)
    elif st == "overdue":
        qs = qs.filter(status__in=OPEN_STATES, required_by__lt=t)
    elif st == "due7":
        qs = qs.filter(status__in=OPEN_STATES, required_by__gte=t, required_by__lte=t + dt.timedelta(days=7))
    elif st:
        qs = qs.filter(status=st)
    for k in ("category", "owner_party", "source", "priority", "control", "package"):
        if params.get(k):
            qs = qs.filter(**{k: params[k]})
    t_ = params.get("type")
    if t_ in ("Controlled", "Uncontrolled"):
        qs = qs.filter(source="register", control=t_)
    elif t_ == "Manual":
        qs = qs.filter(source="manual")
    if params.get("area"):
        qs = qs.filter(categories__contains=[{"area": params["area"]}]) if params["area"] != NO_AREA else qs.filter(source="register", categories=[])
    if params.get("item"):
        qs = qs.filter(categories__contains=[{"item": params["item"]}])
    if params.get("linked") == "1":
        qs = qs.filter(activities__isnull=False).distinct()
    elif params.get("linked") == "0":
        qs = qs.filter(activities__isnull=True)
    if params.get("critical") == "1":
        qs = qs.filter(critical=True)
    if params.get("unassigned") == "1":
        qs = qs.filter(owner_party="", owner_user__isnull=True)
    if params.get("escalated") == "1":
        qs = qs.filter(escalation__gte=1)
    hz = params.get("horizon")
    if hz in ("v4w", "v4m"):
        qs = qs.filter(**{f"activities__in_{hz[1:]}": True}).distinct()
    if params.get("activity"):
        qs = qs.filter(activities__id=params["activity"])
    if params.get("item"):
        qs = qs.filter(items__id=params["item"])
    if params.get("mine") == "1" and user:
        qs = qs.filter(owner_user=user)
    order = params.get("ordering") or ""
    allowed = {"number", "title", "category", "owner_party", "required_by", "forecast_date", "priority", "status", "v4w", "v4m", "date_identified", "escalation"}
    if order.lstrip("-") in allowed:
        if order.lstrip("-") == "priority":
            from django.db.models import Case, IntegerField, Value, When
            qs = qs.annotate(_p=Case(*[When(priority=p, then=Value(i)) for i, p in enumerate(PRIORITIES)], output_field=IntegerField()))
            qs = qs.order_by(("-" if order.startswith("-") else "") + "_p", "required_by")
        else:
            qs = qs.order_by(order, "number")
    else:
        from django.db.models import Case, IntegerField, Value, When
        qs = qs.annotate(_o=Case(When(status__in=OPEN_STATES, then=Value(0)), default=Value(1), output_field=IntegerField())).order_by("_o", "required_by", "number")
    return qs


# ---------------------------------------------------------------- lifecycle actions
EDITABLE = {"title": "Constraint", "description": "Description", "category": "Category", "owner_party": "Responsible party", "conclusion": "Conclusion",
            "package": "WBS / package", "required_by": "Required clearance", "forecast_date": "Forecast resolution", "priority": "Priority", "critical": "Critical path",
            "impact": "Impact", "control": "Controllability", "owner_user": "Accountable owner"}
MANAGE_ONLY = {"required_by", "priority", "critical", "owner_user", "owner_party", "category"}


def _date(v, label):
    if v in (None, ""):
        return None
    try:
        d = dt.date.fromisoformat(str(v)[:10])
    except ValueError:
        raise ValidationError({label: "Enter a real date (YYYY-MM-DD)."})
    if not dt.date(2000, 1, 1) <= d <= dt.date(2100, 12, 31):
        raise ValidationError({label: "The date must be between 2000 and 2100."})
    return d


def _user_on(project, uid):
    from apps.accounts.models import User
    if uid in (None, ""):
        return None
    u = User.objects.filter(pk=uid, is_active=True).first()
    if not u or not (u.memberships.filter(project=project).exists()):
        raise ValidationError({"owner_user": "Choose a member of this project's team."})
    return u


def _apply(c, data, role, user):
    ch = []
    for f, label in EDITABLE.items():
        if f not in data:
            continue
        if f in MANAGE_ONLY and not can_manage(role):
            continue
        v = data[f]
        if f in ("required_by", "forecast_date"):
            v = _date(v, f)
        elif f == "critical":
            v = bool(v)
        elif f == "owner_user":
            v = _user_on(c.project, v)
        elif f == "priority":
            if v not in PRIORITIES:
                raise ValidationError({"priority": "Choose Low, Medium, High or Critical."})
        elif f == "control":
            if v not in ("", "Controlled", "Uncontrolled"):
                raise ValidationError({"control": "Choose Controlled or Uncontrolled."})
        elif f == "owner_party":
            from apps.core.departments import departments, normalize
            v = normalize(str(v or ""))
            if v and v not in departments():
                raise ValidationError({"owner_party": "Choose a department from the Responsible department list."})
        else:
            v = str(v or "").strip()[:300 if f != "description" and f != "impact" else 4000]
        old = getattr(c, f)
        if (old.pk if hasattr(old, "pk") else old) != (v.pk if hasattr(v, "pk") else v):
            ch.append({"field": f, "label": label, "from": str(getattr(old, "full_name", old) or ""), "to": str(getattr(v, "full_name", v) or "")})
            setattr(c, f, v)
            if f == "required_by":
                c.required_manual = True
            if f == "owner_party":
                c.assigned_at = timezone.now()
            if f == "owner_party" and v and c.pk:
                from apps.core.services import department_team, head_office, tell
                tell(department_team(c.project, v), head_office(v), f"{c.project.code}: {c.number} assigned to {v}", c.title, "warning", c.project,
                     f"/p/{c.project.code}/constraints-management?c={c.id}", actor=user)
            if f == "owner_user" and v and v != user:
                notify([v], f"{c.project.code}: constraint {c.number} assigned to you", c.title, "warning", c.project, f"/p/{c.project.code}/constraints-management?c={c.id}")
            if f == "category" and v:
                ensure_lookup_values("c_category", [v], user, c.project)
    if not c.title.strip():
        raise ValidationError({"title": "Describe the constraint."})
    if c.forecast_date and c.forecast_date < c.date_identified:
        raise ValidationError({"forecast_date": "The forecast cannot be before the date the constraint was identified."})
    return ch


def create(project, data, user, role):
    if not can_edit(role):
        raise PermissionDenied("Your role cannot raise constraints.")
    from apps.lookahead.models import Activity
    st = SystemSetting.get()
    c = Constraint(project=project, number=next_number(project), source="manual", date_identified=_date(data.get("date_identified"), "date_identified") or today(),
                   created_by=user, title="", assigned_at=timezone.now())
    ch = _apply(c, {k: v for k, v in data.items() if k in EDITABLE}, "*", user)   # whoever raises it sets category, owner and dates
    errs = {}
    if not c.category:
        errs["category"] = "Choose a category."
    if not c.owner_party and not c.owner_user:
        errs["owner_party"] = "Assign a responsible department or an accountable owner."
    if c.date_identified > today():
        errs["date_identified"] = "The identification date cannot be in the future."
    if errs:
        raise ValidationError(errs)
    ids = data.get("activities") or []
    if not isinstance(ids, list):
        ids = [ids]
    acts = list(shown(project, Activity).filter(pk__in=[i for i in ids if str(i).isdigit()]))
    if not acts:
        raise ValidationError({"activities": "Link the constraint to at least one activity (it can hold several)."})
    if acts:
        need, req = _need_and_required(project, [a.start for a in acts], [], st.clearance_buffer_days)
        c.need_date = need
        if not c.required_by:
            c.required_by = req
        for k in ("v4w", "v4m"):
            setattr(c, k, sum((getattr(a, k) or 0) for a in acts))
    if not c.required_by:
        raise ValidationError({"required_by": "Set the required clearance date (or link an activity to calculate it)."})
    c.required_source = "manual" if c.required_manual else "calculated"
    if c.required_by and c.need_date and c.required_by > c.need_date:
        raise ValidationError({"required_by": f"Clear it before the work starts ({c.need_date:%d %b %Y})."})
    c.save()
    from .models import ConstraintLine
    c.activities.set(acts)
    ConstraintLine.objects.bulk_create([ConstraintLine(constraint=c, activity=a, action_date=c.required_by, date_source="manual", identified=c.date_identified) for a in acts])
    event(c, user, role, "Identified & registered", data.get("note") or "", ch)
    return c


def update(c, data, user, role):
    if not can_edit_c(c, user, role) and not (c.owner_user_id == user.id):
        raise PermissionDenied("You can change the constraints of your department only." if can_edit(role) else "Your role cannot change constraints.")
    if c.status == "closed":
        raise ValidationError("Reopen the constraint before changing it.")
    ch = _apply(c, data, role, user)
    if ch:
        c.save()
        event(c, user, role, "Updated", data.get("note") or "", ch)
    return len(ch)


def _evidence(data):
    ev = (data.get("evidence") or "").strip()
    if not ev:
        raise ValidationError({"evidence": "Give the evidence that it is cleared — a reference, document, approval or inspection."})
    return ev


def _clear_date(data, earliest):
    ad = _date(data.get("actual_date"), "actual_date") or today()
    if ad > today():
        raise ValidationError({"actual_date": "The clearance date cannot be in the future."})
    if ad < earliest:
        raise ValidationError({"actual_date": f"The clearance date cannot be before the constraint was identified ({earliest:%d %b %Y})."})
    return ad


def close_constraint(c, ev, ad, user, role, how="Closed — work released", from_task=None):
    """Close a constraint on date `ad` with evidence `ev`: every activity it holds is released. Its tasks still open are
    cancelled (the constraint no longer needs them), unless the closure comes from its last task."""
    from . import workflow as wf
    from .models import ConstraintLine
    p = c.project
    with transaction.atomic():
        opn = list(c.lines.filter(status="open").select_related("activity"))
        for l in opn:
            close_line(l, "constraint", ad, user, ev)
        ConstraintLine.objects.bulk_update(opn, LINE_FIELDS)
        c.status, c.evidence, c.actual_date, c.verified_by, c.verified_at = "closed", ev[:4000], ad, user, timezone.now()
        c.status_since = timezone.now()
        c.save()
        roll_up(c, user, role)
        event(c, user, role, how, f"{ev}\n{len(opn)} activit{'y' if len(opn) == 1 else 'ies'} released: "
              + ", ".join(l.activity.activity_id for l in opn)[:3000],
              [{"field": "status", "label": "Status", "from": "Open", "to": "Closed"},
               {"field": "actual_date", "label": "Clearance date", "from": "", "to": ad.isoformat()}])
        from . import tasks as T
        T.cancel_open(c, user, role, exclude=from_task)
    if c.owner_user_id and c.owner_user_id != getattr(user, "id", None):
        notify([c.owner_user], f"{p.code}: {c.number} closed", c.title, "info", p, f"/p/{p.code}/constraints-management?c={c.id}")
    wf.revenue_release(c, opn, user)
    return c


def act(c, action, data, user, role):
    from . import workflow as wf
    from .models import ConstraintLine
    note = (data.get("note") or "").strip()
    p = c.project
    link = f"/p/{p.code}/constraints-management?c={c.id}"
    if action in ("request_closure", "not_ours"):
        wf.submit(c, "closure" if action == "request_closure" else "not_ours", data, user, role)
        return c
    if action == "decide":
        wf.decide(c, data, user, role)
        c.refresh_from_db()
        return c
    if action == "close":
        # 6.18: no direct closure — a constraint closes through its tasks: the responsible department completes them, the
        # closure request goes to the PCM, and the PCM's confirmation closes it and releases its work.
        raise ValidationError(DIRECT_CLOSE_MSG)
    if action in ("close_line", "reopen_line"):
        if not can_manage(role):
            raise PermissionDenied("Only the Project Controls Manager closes or reopens the activities of a constraint.")
        ids = data.get("lines") or ([data["line"]] if data.get("line") else [])
        lines = list(c.lines.filter(pk__in=[i for i in ids if str(i).isdigit()]).select_related("activity", "constraint__project"))
        if not lines:
            raise ValidationError({"lines": "Choose the activities."})
        with transaction.atomic():
            if action == "close_line":
                if any(not l.is_open for l in lines):
                    raise ValidationError("Choose open activities only.")
                if c.status == "open" and not c.lines.filter(status="open").exclude(pk__in=[l.pk for l in lines]).exists():
                    raise ValidationError("These are the constraint's last open activities — they are released when the constraint closes: "
                                          "complete its tasks in the Clearance Task Register; the PCM confirms the closure.")
                ev = _evidence(data)
                ad = _clear_date(data, min(l.identified for l in lines))
                for l in lines:
                    close_line(l, "person", ad, user, ev)
                msg = "Activities released"
            else:
                if any(l.is_open for l in lines):
                    raise ValidationError("Choose closed activities only.")
                if not note:
                    raise ValidationError({"note": "Say why the activity is reopened."})
                cleared = [l.activity.activity_id for l in lines if not still_shown(l)]
                if cleared:
                    raise ValidationError(f"The look-ahead no longer shows {', '.join(cleared)} under this constraint — it cannot be reopened here.")
                for l in lines:
                    open_line(l)
                msg = "Activities reopened"
            ConstraintLine.objects.bulk_update(lines, LINE_FIELDS)
            event(c, user, role, msg, (note or data.get("evidence") or "").strip(),
                  [{"field": "activities", "label": msg, "from": "", "to": ", ".join(l.activity.activity_id for l in lines)[:3000]}])
            roll_up(c, user, role)
        if action == "close_line":
            wf.revenue_release(c, lines, user)
        return c
    if action == "reopen":
        if not can_manage(role):
            raise PermissionDenied("Only the Project Controls Manager reopens constraints.")
        if c.status != "closed":
            raise ValidationError("Only closed constraints can be reopened.")
        if not note:
            raise ValidationError({"note": "Say why it is reopened."})
        back = [l for l in c.lines.filter(status="closed").exclude(closed_how="source").select_related("activity", "constraint__project") if still_shown(l)]
        if not back:
            raise ValidationError("Every activity of this constraint is cleared in the look-ahead — there is nothing to reopen.")
        with transaction.atomic():
            for l in back:
                open_line(l)
            ConstraintLine.objects.bulk_update(back, LINE_FIELDS)
            c.status, c.actual_date, c.verified_by, c.verified_at, c.status_since = "open", None, None, None, timezone.now()
            c.save()
            event(c, user, role, "Reopened", note, [{"field": "activities", "label": "Activities reopened", "from": "", "to": ", ".join(l.activity.activity_id for l in back)[:3000]}])
            roll_up(c, user, role)
        return c
    if action == "escalate":
        manual = wf.can_escalate_overdue(c, user, role)
        if not can_manage(role) and not manual:
            raise PermissionDenied("Only the PCM escalates constraints; a Head of Department escalates the department's overdue constraints.")
        lvl = int(data.get("level", c.escalation + 1))
        if not 0 <= lvl <= 3:
            raise ValidationError({"level": "Choose an escalation level from 0 to 3."})
        if not can_manage(role) and lvl < c.escalation:
            raise PermissionDenied("Only the PCM lowers an escalation.")
        if lvl > c.escalation and not note:
            raise ValidationError({"note": "Explain what support is needed."})
        if lvl == c.escalation:
            raise ValidationError("The constraint is already at that level.")
        c.escalation = lvl
        msg = f"Escalation: {ESC_LABEL[lvl]}" + (" (manual escalation — overdue)" if manual and not can_manage(role) else "")
        from apps.accounts.roles import ESCALATION
        from apps.core.services import global_with, team_with, tell
        perm = ESCALATION.get(lvl)
        who = list((team_with(p, perm) if lvl == 1 else global_with(perm)) if perm else [])
        dept = c.owner_party
        from apps.core.services import head_office
        late = c.required_by is not None and c.required_by < today()
        tell(who, [*wf.escalation_cc(c), *((list(head_office(dept)) + list(head_office(dept, heads=True))) if late else [])], f"{p.code}: constraint {c.number} escalated — {ESC_LABEL[lvl]}",
             f"{c.title} — {note}" if note else c.title, "danger", p, link, actor=user)
        event(c, user, role, msg, note)
        c.save()
        return c
    if action == "withdraw":
        wf.withdraw(c, data, user, role)
        return c
    if action == "link":
        if not can_edit_c(c, user, role):
            raise PermissionDenied("Your role does not link activities to this constraint.")
        if c.source == "register":
            raise ValidationError("A look-ahead constraint holds the activities the look-ahead gives it (same constraint and remark). Raise a constraint by hand to group other activities.")
        from apps.lookahead.models import Activity
        add = list(shown(p, Activity).filter(pk__in=data.get("add") or []))
        rem = list(Activity.objects.filter(project=p, pk__in=data.get("remove") or []))
        cur = set(c.lines.values_list("activity_id", flat=True))
        if rem and not (cur - {a.id for a in rem}) | {a.id for a in add}:
            raise ValidationError("A constraint raised by hand stays linked to at least one activity — link another one before unlinking this one.")
        if not add and not rem:
            raise ValidationError("Choose the activities to link or unlink.")
        with transaction.atomic():
            new = [a for a in add if a.id not in cur]
            ConstraintLine.objects.bulk_create([ConstraintLine(constraint=c, activity=a, action_date=c.required_by, date_source="manual", identified=today()) for a in new])
            c.lines.filter(activity__in=rem).delete()
            c.activities.add(*add)
            c.activities.remove(*rem)
            event(c, user, role, "Activities linked" if add else "Activities unlinked", note,
                  [{"field": "activities", "label": "Linked activities", "from": ", ".join(a.activity_id for a in rem), "to": ", ".join(a.activity_id for a in add)}])
            roll_up(c, user, role)
        return c
    if action == "comment":
        if not can_comment(c, user, role):
            raise PermissionDenied("Your role does not comment on this constraint.")
        if not note:
            raise ValidationError({"note": "Write a comment."})
        event(c, user, role, "Comment", note)
        return c
    raise ValidationError("Unknown action.")


# ---------------------------------------------------------------- KPIs
def _pct(a, b):
    return round(a * 100 / b, 1) if b else None


def _overdue_days(c, t):
    return (t - c.required_by).days if c.is_open and c.required_by and c.required_by < t else 0


OD_BUCKETS = [("1–7 days", 1, 7), ("8–30 days", 8, 30), ("31–60 days", 31, 60), ("61–90 days", 61, 90), ("Over 90 days", 91, 10 ** 6)]


def kpis(project):
    t = today()
    cs = list(Constraint.objects.filter(**scope(project)).filter(constraint_q(project)).select_related("project"))
    live = cs
    opn = [c for c in live if c.is_open]
    overdue = [c for c in opn if c.required_by and c.required_by < t]
    od = {c.id: _overdue_days(c, t) for c in opn}
    closed = [c for c in live if c.status == "closed"]
    timed = [c for c in closed if c.required_by and c.actual_date]
    on_time = [c for c in timed if c.actual_date <= c.required_by]
    due_window = [c for c in live if c.required_by and c.required_by <= t]
    cleared_by_req = [c for c in due_window if c.status == "closed" and c.actual_date and c.actual_date <= c.required_by]
    crit = [c for c in opn if c.critical]
    aging = [(t - c.date_identified).days for c in opn]
    buckets = Counter("0–7 days" if a <= 7 else "8–30 days" if a <= 30 else "31–60 days" if a <= 60 else "Over 60 days" for a in aging)

    def stats(group):
        o = [c for c in group if c.is_open]
        ov = [c for c in o if od[c.id] > 0]
        days = [od[c.id] for c in ov]
        return {"total": len(group), "open": len(o), "overdue": len(ov), "closed": sum(1 for c in group if c.status == "closed"),
                "avg_overdue": round(sum(days) / len(days), 1) if days else 0,
                "max_overdue": max(days) if days else 0, "v4w": float(sum(c.v4w for c in o)), "v4m": float(sum(c.v4m for c in o)),
                "v4w_overdue": float(sum(c.v4w for c in ov)),
                "from_file": sum(1 for c in o if c.required_source == "file"), "calculated": sum(1 for c in o if c.required_source == "calculated")}

    TY = types_shown()
    by_type = {ty: stats([c for c in live if ctype(c) == ty]) for ty in TY}

    def areas(ty):
        """Open constraints per readiness area (an activity with two open areas counts in both)."""
        g = defaultdict(lambda: {"open": 0, "overdue": 0, "v4w": 0.0, "v4m": 0.0, "items": Counter()})
        for c in opn:
            if ctype(c) != ty:
                continue
            cats = c.categories or [{"area": NO_AREA, "item": ""}]
            for x in cats:
                r = g[x["area"]]
                r["open"] += 1
                r["overdue"] += od[c.id] > 0
                r["v4w"] += float(c.v4w)
                r["v4m"] += float(c.v4m)
                if x["item"]:
                    r["items"][x["item"]] += 1
        order = AREAS + [NO_AREA]
        return [{"area": k, **{kk: vv for kk, vv in v.items() if kk != "items"}, "items": [{"item": i, "n": n} for i, n in v["items"].most_common()]}
                for k, v in sorted(g.items(), key=lambda kv: order.index(kv[0]) if kv[0] in order else 99)]

    def top(ty, attr, n=10):
        cnt = defaultdict(lambda: {"open": 0, "overdue": 0, "v4m": 0.0})
        for c in opn:
            if ctype(c) == ty:
                k = getattr(c, attr) or "(not recorded)"
                cnt[k]["open"] += 1
                cnt[k]["overdue"] += od[c.id] > 0
                cnt[k]["v4m"] += float(c.v4m)
        return sorted(({"name": k, **v} for k, v in cnt.items()), key=lambda x: (-x["open"], x["name"]))[:n]

    def grp(attr):
        g = defaultdict(lambda: {"open": 0, "overdue": 0, "closed": 0, "v4w": 0.0, "v4m": 0.0})
        for c in live:
            k = getattr(c, attr) or "(not set)"
            if c.is_open:
                g[k]["open"] += 1
                g[k]["v4w"] += float(c.v4w)
                g[k]["v4m"] += float(c.v4m)
                g[k]["overdue"] += od[c.id] > 0
            elif c.status == "closed":
                g[k]["closed"] += 1
        return sorted(({"name": k, **v} for k, v in g.items()), key=lambda x: (-x["open"], -x["closed"], x["name"]))

    od_buckets = [{"bucket": b, **{ty: sum(1 for c in overdue if ctype(c) == ty and lo <= od[c.id] <= hi) for ty in TY}} for b, lo, hi in OD_BUCKETS]
    w0 = saturday(t)
    tl = [{"week": "Overdue", "n": len(overdue), "critical": sum(1 for c in overdue if c in crit), **{ty: sum(1 for c in overdue if ctype(c) == ty) for ty in TY}}]
    for i in range(8):
        a, b = w0 + dt.timedelta(days=7 * i), w0 + dt.timedelta(days=7 * i + 6)
        sel = [c for c in opn if c.required_by and max(a, t) <= c.required_by <= b]
        tl.append({"week": f"W{i + 1}", "from": a.isoformat(), "n": len(sel), "critical": sum(1 for c in sel if c in crit), **{ty: sum(1 for c in sel if ctype(c) == ty) for ty in TY}})
    life = {"identify": len(live), "register": sum(1 for c in live if c.category and c.required_by),
            "assign": sum(1 for c in live if c.owner_party or c.owner_user_id), "close": len(closed)}
    from apps.lookahead.models import Activity
    acts = shown(project, Activity).filter(in_4w=True)
    from .models import ConstraintLine
    blocked = set(ConstraintLine.objects.filter(constraint__in=[c.id for c in opn], status="open").values_list("activity_id", flat=True))
    ready_n = ready_v = blk_n = blk_v = na_n = na_v = 0
    tot_v = 0.0
    for a in acts.only("id", "status", "v4w"):
        v = float(a.v4w)
        tot_v += v
        if a.id in blocked or a.status in ("Controlled", "Uncontrolled"):
            blk_n, blk_v = blk_n + 1, blk_v + v
        elif a.status == "No Issue":
            ready_n, ready_v = ready_n + 1, ready_v + v
        else:
            na_n, na_v = na_n + 1, na_v + v
    m4 = shown(project, Activity).filter(in_4m=True)
    m4n = m4.count()
    m4set = m4.exclude(status="").count()
    days = [od[c.id] for c in overdue]
    worst = sorted(overdue, key=lambda c: -od[c.id])[:10]
    # activities held and released (constraint lines); an activity held by two constraints counts once in the amounts
    lines = list(ConstraintLine.objects.filter(constraint__in=[c.id for c in live]).select_related("activity").only(
        "status", "constraint_id", "released_v4w", "released_v4m", "action_date", "activity__id", "activity__v4w", "activity__v4m"))
    cmap = {c.id: c for c in live}
    held = {l.activity_id: l.activity for l in lines if l.is_open}
    rel_acts = {l.activity_id for l in lines if not l.is_open} - set(held)
    bycol = defaultdict(lambda: {"constraints": set(), "open": set(), "lines_open": 0, "lines_released": 0, "overdue": 0, "v4w": 0.0, "v4m": 0.0, "rel_v4w": 0.0, "rel_v4m": 0.0})
    for l in lines:
        c = cmap[l.constraint_id]
        g = bycol[column_label(c.column) if c.source == "register" else "Raised by the team"]
        g["constraints"].add(c.id)
        if c.is_open:
            g["open"].add(c.id)
        if l.is_open:
            g["lines_open"] += 1
            g["overdue"] += bool(l.action_date and l.action_date < t)
            g["v4w"] += float(l.activity.v4w or 0)
            g["v4m"] += float(l.activity.v4m or 0)
        else:
            g["lines_released"] += 1
            g["rel_v4w"] += float(l.released_v4w)
            g["rel_v4m"] += float(l.released_v4m)
    by_column = sorted(({"name": k, **{kk: (len(vv) if isinstance(vv, set) else vv) for kk, vv in v.items()}} for k, v in bycol.items()), key=lambda x: (-x["lines_open"], x["name"]))
    for x in by_column:
        x["closed"] = x["constraints"] - x["open"]
        x["revenue_v4w"], x["revenue_v4m"] = x["v4w"] + x["rel_v4w"], x["v4m"] + x["rel_v4m"]
    return {
        "open": len(opn), "overdue": len(overdue), "critical_open": len(crit), "critical_overdue": sum(1 for c in overdue if c in crit),
        "unassigned": sum(1 for c in opn if not c.owner_party and not c.owner_user_id), "escalated": sum(1 for c in opn if c.escalation >= 1),
        "due_7": sum(1 for c in opn if c.required_by and t <= c.required_by <= t + dt.timedelta(days=7)),
        "forecast_late": sum(1 for c in opn if c.forecast_date and c.required_by and c.forecast_date > c.required_by),
        "closed": len(closed), "total": len(live),
        "clearance_rate": _pct(len(cleared_by_req), len(due_window)), "cleared_on_time": len(on_time), "cleared_timed": len(timed),
        "on_time_rate": _pct(len(on_time), len(timed)),
        "avg_age_open": round(sum(aging) / len(aging), 1) if aging else None,
        "avg_days_to_clear": round(sum((c.actual_date - c.date_identified).days for c in closed if c.actual_date) / len(closed), 1) if closed else None,
        "avg_overdue": round(sum(days) / len(days), 1) if days else 0, "max_overdue": max(days) if days else 0,
        "exposure_v4w": float(sum((a.v4w or 0) for a in held.values())), "exposure_v4m": float(sum((a.v4m or 0) for a in held.values())),
        "lines": {"open": sum(1 for l in lines if l.is_open), "released": sum(1 for l in lines if not l.is_open), "activities_held": len(held),
                  "activities_released": len(rel_acts), "released_v4w": float(sum(l.released_v4w for l in lines)), "released_v4m": float(sum(l.released_v4m for l in lines)),
                  "overdue": sum(1 for l in lines if l.is_open and l.action_date and l.action_date < t)},
        "by_column": by_column,
        "overdue_v4w": float(sum(c.v4w for c in overdue)), "overdue_v4m": float(sum(c.v4m for c in overdue)),
        "critical_exposure_v4w": float(sum(c.v4w for c in crit)), "critical_exposure_v4m": float(sum(c.v4m for c in crit)),
        "aging": [{"bucket": b, "n": buckets.get(b, 0)} for b in ("0–7 days", "8–30 days", "31–60 days", "Over 60 days")],
        "overdue_buckets": od_buckets, "types": TY, "by_type": by_type,
        "areas": {"Controlled": areas("Controlled"), "Uncontrolled": areas("Uncontrolled")},
        "top_constraints": {"Controlled": top("Controlled", "title"), "Uncontrolled": top("Uncontrolled", "title")},
        "uncontrolled_parties": top("Uncontrolled", "owner_party"),
        "by_category": grp("category"), "by_owner": grp("owner_party"), "by_source": grp("source"), "by_priority": grp("priority"),
        "by_status": {s_: sum(1 for c in cs if c.status == s_) for s_, _ in Constraint.STATUS},
        "timeline": tl, "lifecycle": life,
        "readiness": {"activities": ready_n + blk_n + na_n, "value": tot_v, "ready": ready_n, "ready_value": ready_v, "constrained": blk_n,
                      "constrained_value": blk_v, "not_assessed": na_n, "not_assessed_value": na_v, "ready_pct": _pct(ready_v, tot_v)},
        "lookahead_maintained": _pct(m4set, m4n), "lookahead_activities": m4n,
        "critical_list": [c_dict(c) for c in sorted(crit, key=lambda c: (c.required_by or dt.date.max))[:8]],
        "worst_overdue": [c_dict(c) for c in worst],
        "today": t.isoformat(),
    }


# ---------------------------------------------------------------- Constraints Management
MANUAL = "manual"


def report_lines(project, params, status=None):
    """Constraint lines in the Constraints Management scope (look-ahead constraints and those raised by hand), with its filters."""
    from .models import ConstraintLine
    cq = Constraint.objects.filter(**scope(project)).filter(constraint_q(project))
    qs = ConstraintLine.objects.filter(constraint__in=cq).select_related("activity", "constraint", "constraint__project", "closed_by")
    if status in ("open", "closed"):
        qs = qs.filter(constraint__status=status)          # open / closed constraints, with all their activities
    if params.get("line") in ("open", "closed"):
        qs = qs.filter(status=params["line"])
    if params.get("control") in ("Controlled", "Uncontrolled"):
        qs = qs.filter(activity__status=params["control"])
    if params.get("schedule") in ("int", "ext"):
        qs = qs.filter(activity__schedule=params["schedule"])
    if params.get("owner_party"):
        qs = qs.filter(constraint__owner_party="" if params["owner_party"] == "Not assigned" else params["owner_party"])
    if params.get("area"):
        qs = qs.filter(constraint__category=params["area"])
    if params.get("column"):
        qs = qs.filter(constraint__column=params["column"]) if params["column"] != MANUAL else qs.filter(constraint__source="manual")
    if params.get("c") and str(params["c"]).isdigit():
        qs = qs.filter(constraint_id=int(params["c"]))
    hz = params.get("horizon")
    if hz in ("v4w", "v4m"):
        qs = qs.filter(**{f"activity__in_{hz[1:]}": True})
    if params.get("overdue") == "1":
        qs = qs.filter(status="open", action_date__lt=today())
    if params.get("critical") == "1":
        qs = qs.filter(activity__critical=True)                   # activities on the critical path
    if params.get("unassigned") == "1":
        qs = qs.filter(Q(constraint__owner_party__in=("", "Not assigned")) & Q(constraint__owner_user__isnull=True))
    if params.get("escalated") == "1":
        qs = qs.filter(constraint__escalation__gte=1)
    if params.get("due") in ("month", "quarter"):              # 6.19: action date (required clearance) this month / quarter
        a, e = current_bounds(params["due"])
        qs = qs.filter(constraint__required_by__gte=a, constraint__required_by__lte=e)
    q = _clean(params.get("q"))
    if q:
        rq = Q()
        for k in CKEYS:                                         # the constraint's own remarks of each activity
            rq |= Q(constraint__column=k, **{f"activity__r_{k}__icontains": q})
        qs = qs.filter(Q(activity__activity_id__icontains=q) | Q(activity__name__icontains=q) | rq
                       | Q(constraint__title__icontains=q) | Q(constraint__number__iexact=q) | Q(constraint__owner_party__icontains=q))
    return qs


def _count(xs):
    return [{"name": k, "n": v} for k, v in Counter(xs).most_common()]


def _distinct_amounts(xs):
    """Revenue and released amounts counting each activity once (an activity can sit under several constraints):
    revenue = its budgeted total cost; released = that amount once none of its lines here is still open."""
    acts = {}
    for x in xs:
        e = acts.setdefault(x["id"], {"open": False, "v4w": 0.0, "v4m": 0.0, "r4w": 0.0, "r4m": 0.0})
        e["open"] |= x["line_status"] == "open"
        e["v4w"], e["v4m"] = max(e["v4w"], x["revenue_v4w"]), max(e["v4m"], x["revenue_v4m"])
        e["r4w"], e["r4m"] = max(e["r4w"], x["released_v4w"]), max(e["r4m"], x["released_v4m"])
    v = list(acts.values())
    return ({"revenue_v4w": sum(e["v4w"] for e in v), "revenue_v4m": sum(e["v4m"] for e in v)},
            {"released_v4w": sum(e["r4w"] for e in v if not e["open"]), "released_v4m": sum(e["r4m"] for e in v if not e["open"])})


def constraints_report(project, params):
    """Constraints Management, read from the look-ahead constraints directly — two levels:
      Level 1 — the constraint (Subcontractor (Procurement), Shop Drawings (Engineering) …, No constraint selected, or one
                raised by the team), with its C-number;
      Level 2 — the activities it holds, each with that constraint's own remarks (“Remarks for …”) and action date
                (“Action date for …”).
    A constraint is closed at once (all its activities) or activity by activity."""
    st = params.get("status", "open")
    lines = list(report_lines(project, params, st if st in ("open", "closed") else None))
    t = today()
    cons = {}
    for l in lines:
        c = l.constraint
        x = line_dict(l, t)
        x["project"] = c.project.code
        k = cons.setdefault(c.id, {"constraint": c.id, "number": c.number, "title": c.title, "project": c.project.code, "source": c.source,
                                   "column": c.column if c.source == "register" else MANUAL,
                                   "column_label": column_label(c.column) if c.source == "register" else "Raised by the team",
                                   "area": c.category or NO_AREA, "owner_party": c.owner_party, "status": c.status,
                                   "control": c.control, "required_by": _d(c.required_by), "escalation": c.escalation, "critical": c.critical,
                                   "schedule": c.schedule, "c_overdue": bool(c.is_open and c.required_by and c.required_by < t), "lines": []})
        k["lines"].append(x)
    order = {c: i for i, c in enumerate(list(CKEYS) + [NONE_COL, MANUAL])}
    for k in cons.values():
        ls = sorted(k["lines"], key=lambda x: (x["line_status"] != "open", x["action_date"] or "9999", x["activity_id"]))
        dates = sorted(x["action_date"] for x in ls if x["action_date"])
        k.update({"lines": ls, "n": len(ls), "open": sum(1 for x in ls if x["line_status"] == "open"), "closed": sum(1 for x in ls if x["line_status"] == "closed"),
                  "overdue": sum(1 for x in ls if x["overdue"]), "critical_n": sum(1 for x in ls if x["critical"]),
                  "action_date": dates[0] if dates else None, "action_date_last": dates[-1] if dates else None,
                  "no_action_date": sum(1 for x in ls if not x["action_date"]),
                  "v4w": sum(x["v4w"] for x in ls if x["line_status"] == "open"), "v4m": sum(x["v4m"] for x in ls if x["line_status"] == "open"),
                  "released_v4w": sum(x["released_v4w"] for x in ls), "released_v4m": sum(x["released_v4m"] for x in ls),
                  "revenue_v4w": sum(x["revenue_v4w"] for x in ls), "revenue_v4m": sum(x["revenue_v4m"] for x in ls),
                  "controlled": sum(1 for x in ls if x["readiness"] == "Controlled"), "uncontrolled": sum(1 for x in ls if x["readiness"] == "Uncontrolled")})
    items = sorted(cons.values(), key=lambda k: (k["column"] in (NONE_COL, MANUAL), -k["v4m"], order.get(k["column"], 99), k["project"], k["schedule"], k["title"].casefold()))
    acts = {l.activity_id: l.activity for l in lines}
    held = {l.activity_id: l.activity for l in lines if l.is_open}
    trev, trel = _distinct_amounts([line_dict(l, t) for l in lines])
    return {
        "constraints": items,
        "totals": {"constraints": len(items), "open_constraints": sum(1 for k in items if k["status"] == "open"),
                   "constraints_closed": sum(1 for k in items if k["status"] == "closed"),
                   "activities": len(acts), "lines_open": sum(1 for l in lines if l.is_open), "lines_closed": sum(1 for l in lines if not l.is_open),
                   "v4w": float(sum((a.v4w or 0) for a in held.values())), "v4m": float(sum((a.v4m or 0) for a in held.values())), **trev, **trel,
                   "overdue_constraints": sum(1 for k in items if k["overdue"]),
                   "overdue_lines": sum(1 for l in lines if l.is_open and l.action_date and l.action_date < t),
                   "no_action_date": sum(1 for l in lines if l.is_open and not l.action_date),
                   "critical": sum(1 for a in acts.values() if a.critical), "critical_open": sum(1 for a in held.values() if a.critical),
                   "controlled": sum(1 for a in acts.values() if a.status == "Controlled"),
                   "uncontrolled": sum(1 for a in acts.values() if a.status == "Uncontrolled"),
                   **_due_counts(project, params, st if st in ("open", "closed") else None)},
        "columns": [{"key": k, "label": CLABEL[k]} for k in CKEYS] + [{"key": NONE_COL, "label": "No constraint selected"}, {"key": MANUAL, "label": "Raised by the team"}],
        "today": t.isoformat(),
    }


def _due_counts(project, params, status):
    """Constraints whose action date (required clearance) falls this month / this quarter — same filters, before the period one."""
    rest = {k: v for k, v in params.items() if k != "due"}
    cs = {r["constraint_id"]: r for r in report_lines(project, rest, status).values("constraint_id", "constraint__required_by", "constraint__status", "constraint__v4m")}
    out = {}
    for kind in ("month", "quarter"):
        a, e = current_bounds(kind)
        ks = [r for r in cs.values() if r["constraint__required_by"] and a <= r["constraint__required_by"] <= e]
        out[f"due_{kind}"] = len(ks)
        out[f"due_{kind}_open"] = sum(1 for r in ks if r["constraint__status"] == "open")
        out[f"due_{kind}_v4m"] = float(sum((r["constraint__v4m"] or 0) for r in ks if r["constraint__status"] == "open"))
        out[f"due_{kind}_from"], out[f"due_{kind}_to"] = a.isoformat(), e.isoformat()
        out[f"{kind}_label"] = f"{a:%B %Y}" if kind == "month" else f"Q{(a.month - 1) // 3 + 1} {a.year} ({a:%b} – {e:%b})"
    return out


# ---------------------------------------------------------------- constraint clearance performance (weekly / monthly)
def _mean(xs):
    xs = list(xs)
    return round(sum(xs) / len(xs), 1) if xs else None


def week_start(d):
    """First day of the look-ahead week containing d (System settings → week start day; Saturday by default)."""
    return d - dt.timedelta(days=(d.weekday() - SystemSetting.get().week_start_day) % 7)


def _week_metrics(cs, s, e, ls=None):
    """Last Planner® style constraint-removal measures for the week s..e (inclusive), from each constraint's
    identification date, required clearance date and clearance (closing) date."""
    # due in the week: required clearance date in the week — or, when a constraint was identified after its required date,
    # the week it was identified (it cannot be removed on time)
    due = [c for c in cs if c["req"] and s <= max(c["req"], c["ident"]) <= e]
    on_time = [c for c in due if c["closed"] and c["closed"] <= c["req"]]
    new = [c for c in cs if s <= c["ident"] <= e]
    closed = [c for c in cs if c["closed"] and s <= c["closed"] <= e]
    late = [c for c in closed if c["req"] and c["closed"] > c["req"]]
    open_end = [c for c in cs if c["ident"] <= e and not (c["closed"] and c["closed"] <= e)]
    overdue = [c for c in open_end if c["req"] and c["req"] < e]
    return {
        "due": len(due), "removed_on_time": len(on_time), "crr": round(100 * len(on_time) / len(due), 1) if due else None,
        "new": len(new), "closed": len(closed), "closed_late": len(late), "net": len(new) - len(closed),
        "open": len(open_end), "overdue": len(overdue), "overdue_pct": round(100 * len(overdue) / len(open_end), 1) if open_end else None,
        "avg_age": _mean((e - c["ident"]).days for c in open_end), "avg_days_to_close": _mean((c["closed"] - c["ident"]).days for c in closed),
        "avg_days_late": _mean((c["closed"] - c["req"]).days for c in late),
        "v_open": sum(c["v"] for c in open_end), "v_released": sum(c["v"] for c in closed),
        **({} if ls is None else _line_metrics(ls, s, e)),
    }


def _line_metrics(ls, s, e):
    """Activities released (constraint lines closed) in the period and the amount they release; activities still held at its end."""
    rel = [l for l in ls if l["closed"] and s <= l["closed"] <= e]
    held = [l for l in ls if l["ident"] <= e and not (l["closed"] and l["closed"] <= e)]
    return {"lines_released": len(rel), "v_released": sum(l["v"] for l in rel), "lines_held": len(held), "v_open": sum(l["v"] for l in held)}


PERIODS = ("week", "month", "quarter")


def _month_start(d):
    return d.replace(day=1)


def _quarter_start(d):
    return d.replace(month=(d.month - 1) // 3 * 3 + 1, day=1)


def current_bounds(kind, t=None):
    """This month or this quarter: (first day, last day)."""
    t = t or today()
    a = _month_start(t) if kind == "month" else _quarter_start(t)
    return a, _add_months(a, 1 if kind == "month" else 3) - dt.timedelta(days=1)


def _add_months(d, n):
    y, m = divmod(d.month - 1 + n, 12)
    return d.replace(year=d.year + y, month=m + 1, day=1)


def period_bounds(kind, start):
    """(start, end) of the week, calendar month or quarter starting on `start`."""
    if kind == "month":
        return start, _add_months(start, 1) - dt.timedelta(days=1)
    if kind == "quarter":
        return start, _add_months(start, 3) - dt.timedelta(days=1)
    return start, start + dt.timedelta(days=6)


def period_label(kind, start):
    if kind == "month":
        return f"{start:%B %Y}"
    if kind == "quarter":
        return f"Q{(start.month - 1) // 3 + 1} {start.year}"
    e = start + dt.timedelta(days=6)
    return f"{start:%d %b} – {e:%d %b %Y}" if start.year == e.year else f"{start:%d %b %Y} – {e:%d %b %Y}"


def performance(project, params):
    """Constraint clearance performance of the Constraints Management scope (Controlled / Uncontrolled look-ahead constraints):
    Last Planner®-style measures per week or per month, a selected period compared with any other period, for the
    whole project, each responsible party and each constraint."""
    p = dict(params.items()) if hasattr(params, "items") else dict(params)
    p.pop("status", None)
    kind = p.get("period") if p.get("period") in PERIODS else "week"
    hz = "v4w" if p.get("amount") == "v4w" else "v4m"
    lines = list(report_lines(project, p))                      # same scope and filters as Constraints Management, open and closed
    by_c = defaultdict(list)
    for l in lines:
        by_c[l.constraint_id].append(l)
    t0 = today()
    cs, ls = [], []
    for cid, cl in by_c.items():
        c = cl[0].constraint
        opn = [l for l in cl if l.is_open]
        x = {"constraint": c.id, "number": c.number, "title": c.title, "project": c.project.code, "column_label": column_label(c.column) if c.source == "register" else "Raised by the team",
             "control": c.control, "owner_party": c.owner_party, "required_by": _d(c.required_by), "status": c.status, "schedule": c.schedule,
             "overdue": bool(c.is_open and c.required_by and c.required_by < t0), "days_overdue": (t0 - c.required_by).days if c.is_open and c.required_by and c.required_by < t0 else 0,
             "n": len(cl), "open_lines": len(opn), "v4w": float(sum((l.activity.v4w or 0) for l in opn)), "v4m": float(sum((l.activity.v4m or 0) for l in opn))}
        cs.append({"id": c.id, "ident": c.date_identified, "req": c.required_by, "closed": c.actual_date if c.status == "closed" else None,
                   "party": c.owner_party or "Not assigned", "ckey": c.column or "manual", "v": x[hz], "x": x})
        for l in cl:
            ls.append({"ident": l.identified, "closed": l.closed_on if not l.is_open else None, "party": c.owner_party or "Not assigned", "ckey": c.column or "manual",
                       "v": float(getattr(l, f"released_{hz}") if not l.is_open else (getattr(l.activity, hz) or 0))})
    t = today()
    first = {"week": week_start, "month": _month_start, "quarter": _quarter_start}[kind]
    step = {"week": lambda d, i: d - dt.timedelta(weeks=i), "month": lambda d, i: _add_months(d, -i), "quarter": lambda d, i: _add_months(d, -3 * i)}[kind]
    cur = first(t)
    n = max(4, min(int(p.get("n") or p.get("weeks") or {"week": 12, "month": 6, "quarter": 4}[kind]), {"week": 52, "month": 24, "quarter": 12}[kind]))
    starts = [step(cur, i) for i in range(n - 1, -1, -1)]

    def metrics(items, start, lines_=None):
        a, e = period_bounds(kind, start)
        return _week_metrics(items, a, min(e, t), lines_)

    def head(start):
        a, e = period_bounds(kind, start)
        return {"start": a.isoformat(), "end": e.isoformat(), "label": period_label(kind, a), "current": a == cur, "to_date": e > t}

    sel = first(date_or(p.get("at") or p.get("week")) or step(cur, 1))          # last complete period by default
    cmp_ = first(date_or(p.get("compare")) or step(sel, 1))                     # the period before it by default
    if sel > cur or cmp_ > cur:
        raise ValidationError({"at": "Choose a period that has started."})

    def table(keyf, namef):
        by, byl = defaultdict(list), defaultdict(list)
        for c in cs:
            by[keyf(c)].append(c)
        for l in ls:
            byl[keyf(l)].append(l)
        out = []
        for k, items in by.items():
            se = min(period_bounds(kind, sel)[1], t)
            due_all = [c for c in items if c["req"] and max(c["req"], c["ident"]) <= se]
            closed_all = [c for c in items if c["closed"] and c["closed"] <= se]
            out.append({"key": k, "name": namef(items[0]), "total": len(items), "sel": metrics(items, sel, byl[k]), "cmp": metrics(items, cmp_, byl[k]),
                        "trend": [{k2: m[k2] for k2 in ("crr", "due", "removed_on_time", "open", "closed", "new", "overdue")} for m in (metrics(items, s0) for s0 in starts)],
                        "overall_crr": round(100 * sum(1 for c in due_all if c["closed"] and c["closed"] <= c["req"]) / len(due_all), 1) if due_all else None,
                        "overall_days_to_close": _mean((c["closed"] - c["ident"]).days for c in closed_all),
                        "revenue": sum(l["v"] for l in byl[k]), "released": sum(l["v"] for l in byl[k] if l["closed"]),
                        "lines": len(byl[k]), "lines_released": sum(1 for l in byl[k] if l["closed"]),
                        "open_items": [c["x"] for c in items if c["ident"] <= se and not (c["closed"] and c["closed"] <= se)][:300]})
        return out

    due_all = [c for c in cs if c["req"] and max(c["req"], c["ident"]) <= t]
    st = SystemSetting.get()
    return {
        "period": kind, "periods": [{**head(s0), **metrics(cs, s0, ls)} for s0 in starts],
        "sel": {**head(sel), **metrics(cs, sel, ls)}, "cmp": {**head(cmp_), **metrics(cs, cmp_, ls)},
        "parties": table(lambda c: c["party"], lambda c: c["party"]),
        "constraints": table(lambda c: c["ckey"], lambda c: column_label(c["ckey"]) if c["ckey"] != "manual" else "Raised by the team"),
        "overall": {"constraints": len(cs), "closed": sum(1 for c in cs if c["closed"]), "lines": len(ls),
                    "lines_released": sum(1 for l in ls if l["closed"]),
                    "revenue": sum(l["v"] for l in ls), "released": sum(l["v"] for l in ls if l["closed"]),
                    "crr": round(100 * sum(1 for c in due_all if c["closed"] and c["closed"] <= c["req"]) / len(due_all), 1) if due_all else None,
                    "avg_days_to_close": _mean((c["closed"] - c["ident"]).days for c in cs if c["closed"]),
                    "first_identified": min((c["ident"] for c in cs), default=None) and min(c["ident"] for c in cs).isoformat()},
        "target": st.crr_target, "week_start_day": st.week_start_day, "today": t.isoformat(), "amount": hz,
    }


def date_or(v):
    try:
        return dt.date.fromisoformat(str(v)) if v else None
    except ValueError:
        raise ValidationError({"at": "Choose a period (YYYY-MM-DD)."})
