"""Guided journeys (6.19) — two end-to-end cycles explained step by step on the project's own live data.

A. From the 4-month look-ahead to a released constraint
   import the 4M look-ahead → constraints updated → the responsible department's constraint (e.g. Procurement) → task created
   → divided and updated → completed (100 %) → closure request → the PCM confirms → amount released and reflected in the
   dashboards, statistics and reports.
B. No Issue activities confirmation
   look-ahead imported → the PCM sends the confirmation request → the PD confirms the look-ahead → the PM classifies each
   No Issue activity (Confirmed / Not Confirmed, or Confirmed automatically) → the PCM / PD review Not Confirmed (return or
   classify as a constraint) → outcome: ready to work, or a constraint in Constraints Management (journey A).

Each step says who acts, where, what happens and what the project shows now; the status of a step (done / now / next)
is read from the data, never assumed. Nothing here changes data.
"""
from django.db.models import Count, Q, Sum
from django.utils import timezone

from apps.core.access import constraint_q, scope, shown
from apps.core.services import department_team

from . import tasks as T
from .models import Constraint, ConstraintLine
from .services import current_bounds, today

UNSET = ("", "Not assigned", "Multiple parties")


def _f(v):
    return float(v or 0)


def _batch(project, kind):
    from apps.core.models import ImportBatch
    b = ImportBatch.objects.filter(project=project, kind=kind).select_related("imported_by").first()
    if not b:
        return None
    d = b.details or {}
    return {"file_name": b.file_name, "at": b.created_at, "by": b.imported_by.full_name if b.imported_by_id else "", "rows": b.rows,
            "data_date": d.get("data_date"), "revision": d.get("revision"), "kind_label": d.get("kind_label") or b.get_kind_display(),
            "by_status": d.get("by_status") or {}, "flags": d.get("flags") or {}, "critical": d.get("critical"), "budget": d.get("budget"),
            "quality": (d.get("quality") or {}).get("grade"), "score": (d.get("quality") or {}).get("score"),
            "constraints": d.get("constraints")}


def _scope_qs(project):
    return Constraint.objects.filter(**scope(project)).filter(constraint_q(project))


def _pick(project, cid, dept):
    """The example constraint: the one asked for, else the department's constraint that went through the whole cycle (closed
    by the PCM's confirmation of its tasks), then one waiting for the PCM, then one with an active task, else its open
    constraint holding the most."""
    qs = _scope_qs(project)
    if cid and str(cid).isdigit():
        c = qs.filter(pk=int(cid)).first()
        if c:
            return c
    d = qs.filter(owner_party=dept)
    for q in (d.filter(status="closed", requests__kind="tasks", requests__decision="confirmed"),
              d.filter(status="open", requests__status="pending", requests__kind="tasks"),
              d.filter(status="open", tasks__status__in=("open", "in_progress"))):
        c = q.order_by("-v4m", "number").first()
        if c:
            return c
    return d.filter(status="open").order_by("-v4m", "number").first() or d.order_by("-actual_date").first()


def _req(r):
    if not r:
        return None
    return {"status": r.status, "decision": r.decision, "decision_label": r.get_decision_display() if r.decision else "", "note": r.note[:600],
            "decision_note": r.decision_note, "requested_by": r.requested_by.full_name if r.requested_by_id else "", "requested_at": r.requested_at,
            "decided_by": r.decided_by.full_name if r.decided_by_id else "", "decided_at": r.decided_at}


def constraint_journey(project, user, role, params):
    dept = params.get("department") or "Procurement"
    imp4m, imp4w = _batch(project, "4m"), _batch(project, "4w")
    qs = _scope_qs(project)
    now = qs.aggregate(open=Count("id", filter=Q(status="open")), closed=Count("id", filter=Q(status="closed")),
                       held_v4m=Sum("v4m", filter=Q(status="open")), held_v4w=Sum("v4w", filter=Q(status="open")))
    lines = ConstraintLine.objects.filter(constraint__in=qs)
    rel = lines.filter(status="closed").aggregate(n=Count("id"), v4m=Sum("released_v4m"), v4w=Sum("released_v4w"))
    ma, me = current_bounds("month")
    rel_m = lines.filter(status="closed", closed_on__gte=ma, closed_on__lte=me).aggregate(n=Count("id"), v4m=Sum("released_v4m"))
    depts = list(qs.exclude(owner_party__in=UNSET).values("owner_party").annotate(open=Count("id", filter=Q(status="open")), n=Count("id")).order_by("owner_party"))
    flags = (imp4m or {}).get("flags") or {}
    from apps.lookahead.models import CLABEL
    reg = []
    for x in qs.filter(source="register").annotate(n=Count("lines"), n_open=Count("lines", filter=Q(lines__status="open"))).order_by("number"):
        lab = CLABEL.get(x.column, "No constraint selected")
        reg.append({"id": x.id, "number": x.number, "label": lab, "owner_party": x.owner_party, "status": x.status, "lines": x.n, "open": x.n_open,
                    "v4m": _f(x.v4m), "v4w": _f(x.v4w), "required_by": x.required_by, "in_file": flags.get(lab), "identified": x.date_identified})
    out_reg = reg
    c = _pick(project, params.get("c"), dept)
    out = {"department": dept, "departments": depts, "register": out_reg, "import_4m": imp4m, "import_4w": imp4w,
           "now": {"open": now["open"], "closed": now["closed"], "held_v4m": _f(now["held_v4m"]), "held_v4w": _f(now["held_v4w"]),
                   "lines_open": lines.filter(status="open").count(), "released_lines": rel["n"], "released_v4m": _f(rel["v4m"]), "released_v4w": _f(rel["v4w"]),
                   "released_month_lines": rel_m["n"], "released_month_v4m": _f(rel_m["v4m"]), "month_label": f"{ma:%B %Y}"},
           "choices": [{"id": x.id, "number": x.number, "title": x.title, "status": x.status, "v4m": _f(x.v4m)}
                       for x in qs.filter(owner_party=c.owner_party if c else dept).order_by("status", "-v4m", "number")[:60]],
           "constraint": None, "steps": []}
    tasks, closure, facts = [], None, None
    if c:
        facts = T.constraint_facts(c)
        tasks = [{"id": t.id, "number": t.number, "title": t.title, "assignee": t.assignee.full_name if t.assignee_id else "", "status": t.status,
                  "status_label": t.get_status_display(), "progress": t.progress, "due_date": t.due_date, "completed_date": t.completed_date,
                  "n_subtasks": t.subtasks.exclude(status="cancelled").count(), "created_at": t.created_at, "start_date": t.start_date,
                  "subtasks": [{"number": x.number, "title": x.title, "assignee": x.assignee.full_name if x.assignee_id else "", "weight": x.weight,
                                "progress": x.progress, "status": x.status, "due_date": x.due_date}
                               for x in t.subtasks.exclude(status="cancelled").select_related("assignee", "task").order_by("seq")],
                  "created_by": t.created_by.full_name if t.created_by_id else "", "updates": t.updates.count()}
                 for t in c.tasks.exclude(status="cancelled").select_related("assignee", "created_by").order_by("created_at")]
        closure = _req(c.requests.filter(kind="tasks").select_related("requested_by", "decided_by").order_by("-requested_at", "-id").first())
        out["constraint"] = {**facts, "owner_people": department_team(project, c.owner_party).count() if c.owner_party not in UNSET else 0}
        out["tasks"], out["closure"] = tasks, closure
        out["events"] = [{"at": e.created_at, "action": e.action, "user": e.user.full_name if e.user_id else "IPCM", "note": (e.note or "")[:240]}
                         for e in c.events.select_related("user").order_by("-created_at", "-id")[:8]]
    # step status, read from the data
    has_imp = bool(imp4m or imp4w)
    has_c = c is not None
    has_task = bool(tasks)
    progressed = any(t["progress"] > 0 or t["status"] == "completed" for t in tasks)
    requested = bool(closure)
    confirmed = bool(closure and closure["decision"] == "confirmed") or bool(c and c.status == "closed" and closure)
    returned = bool(closure and closure["decision"] == "returned" and not (c and c.status == "closed"))
    done = [has_imp, has_imp and project.constraints.exists(), has_c, has_task, progressed, requested and not returned, confirmed, confirmed]
    cur = next((i for i, x in enumerate(done) if not x), len(done))
    out["current"] = cur
    out["returned"] = returned
    return out


NI_TRAIL = ("No Issue", "Look-ahead confirmation", "Returned to the PM", "Classified as")


def _trail(project, a):
    from apps.core.models import AuditLog
    q = Q()
    for w in NI_TRAIL:
        q |= Q(action__startswith=w)
    return [{"at": x.created_at, "action": x.action, "user": x.user_name or "IPCM (automatic)", "role": x.role, "note": (x.note or "")[:300]}
            for x in AuditLog.objects.filter(project=project, entity="activity", entity_id=str(a.pk)).filter(q).order_by("created_at", "id")[:12]]


def no_issue_journey(project, user, role, params):
    from apps.core.models import AuditLog
    from apps.lookahead import noissue as NI
    from apps.lookahead.models import Activity
    imp = _batch(project, "4m") or _batch(project, "4w")
    summ = NI.summary(project, role)
    acts = shown(project, Activity)
    # one example of each outcome, read from the data
    cls_ids = list(AuditLog.objects.filter(project=project, entity="activity", action__startswith="Classified as").order_by("-created_at")
                   .values_list("entity_id", flat=True)[:20])
    ret_ids = list(AuditLog.objects.filter(project=project, entity="activity", action__startswith="Returned to the PM").order_by("-created_at")
                   .values_list("entity_id", flat=True)[:20])
    def first(qs):
        return qs.order_by("activity_id").first()
    outcomes = [
        ("classified", "Not Confirmed → classified as a constraint", first(acts.filter(pk__in=[int(i) for i in cls_ids if i.isdigit()]))),
        ("returned", "Not Confirmed → returned to the PM", first(acts.filter(pk__in=[int(i) for i in ret_ids if i.isdigit()]))),
        ("not_confirmed", "Not Confirmed — waiting for the PCM / PD", first(acts.filter(status="No Issue", ni_state="not_confirmed"))),
        ("confirmed", "Confirmed by the PM", first(acts.filter(status="No Issue", ni_state="confirmed", ni_auto=False))),
        ("auto", "Confirmed automatically", first(acts.filter(status="No Issue", ni_state="confirmed", ni_auto=True))),
        ("pending", "Awaiting the PM", first(acts.filter(status="No Issue", ni_state="pending"))),
        ("not_sent", "Not sent yet", first(acts.filter(NI.window_q(), status="No Issue", ni_state=""))),
    ]
    examples = [{"key": k, "label": l, "id": x.id, "activity_id": x.activity_id} for k, l, x in outcomes if x]
    a = None
    if params.get("a") and str(params["a"]).isdigit():
        a = acts.filter(pk=int(params["a"])).first()
    a = a or next((x for _, _, x in outcomes if x), None)
    ex = None
    if a:
        from apps.lookahead.models import CLABEL
        last = next((x["action"] for x in reversed(_trail(project, a)) if x["action"].startswith("Classified as")), "")
        col = next((k for k, l in CLABEL.items() if last.endswith(l)), None)
        lq = a.constraint_lines.select_related("constraint")
        line = (lq.filter(constraint__column=col).first() if col else None) or lq.order_by("-id").first()
        ex = {"id": a.id, "activity_id": a.activity_id, "name": a.name, "status": a.status, "state": a.ni_state,
              "state_label": a.get_ni_state_display() if a.ni_state else ("Classified as a constraint" if a.status != "No Issue" else "Not sent yet"),
              "requested_at": a.ni_requested_at, "due": a.ni_due, "confirmed_at": a.ni_confirmed_at, "auto": a.ni_auto,
              "confirmed_by": a.ni_confirmed_by.full_name if a.ni_confirmed_by_id else "", "note": a.ni_note, "review_note": a.ni_review_note,
              "v4m": _f(a.v4m), "v4w": _f(a.v4w), "start": a.start, "finish": a.finish, "in_4w": a.in_4w, "in_4m": a.in_4m, "critical": a.critical,
              "wbs": a.wbs_sub or a.wbs_major,
              "trail": ([{"at": a.ni_requested_at, "action": "Sent to the Project Manager for confirmation", "user": "", "role": "",
                          "note": f"Classify by {timezone.localtime(a.ni_due):%d %b %Y %H:%M}" if a.ni_due else ""}] if a.ni_requested_at else [])
                       + _trail(project, a)
                       + ([{"at": a.ni_confirmed_at, "action": "Confirmed automatically", "user": "IPCM (automatic)", "role": "", "note": "Not classified by the deadline"}]
                          if a.ni_auto and a.ni_confirmed_at else []),
              "constraint": {"id": line.constraint_id, "number": line.constraint.number, "title": line.constraint.title, "owner_party": line.constraint.owner_party,
                             "status": line.constraint.status, "required_by": line.constraint.required_by} if line and a.status != "No Issue" else None}
    req = summ.get("request")
    n_cls = AuditLog.objects.filter(project=project, entity="activity", action__startswith="Classified as").count()
    n_ret = AuditLog.objects.filter(project=project, entity="activity", action__startswith="Returned to the PM").count()
    done = [bool(imp), bool(req), bool(req and req["status"] == "confirmed"), summ["pending"] == 0 and summ["confirmed"] + summ["not_confirmed"] + n_cls > 0,
            (n_cls + n_ret > 0) and summ["not_confirmed"] == 0, n_cls > 0 or (summ["confirmed"] > 0 and summ["not_confirmed"] == 0)]
    return {"import": imp, "summary": {k: v for k, v in summ.items() if k != "columns"}, "example": ex, "examples": examples,
            "classified_n": n_cls, "returned_n": n_ret, "current": next((i for i, x in enumerate(done) if not x), len(done)), "done": done}


def journeys(project, user, role, params):
    return {"project": {"id": project.id, "code": project.code, "name": project.name}, "today": today(), "at": timezone.now(),
            "constraint": constraint_journey(project, user, role, params), "no_issue": no_issue_journey(project, user, role, params)}
