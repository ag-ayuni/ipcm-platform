"""Constraint requests, decisions, reminders and escalations (6.14 Roles & Responsibilities matrix).

* Site Department — submits a closure request for a constraint of its department, or a Not Our Responsibility request within
  three days of receiving it (with a justification).
* PCM — decides: closure → No Issue (closed, work released) · Uncontrollable (stays open) · Controllable, transferred to another
  department; Not Our Responsibility → reassign to another department, or reject.
* Reminders 7 days and 1 day before the required clearance date (the department; the final one also to the Head Office Focal
  Point); one day overdue → Head of Department (To), Focal Point, PCM and Super Admin (CC). Heads of Department can escalate
  their department's overdue constraints by hand.
* Revenue release (a constraint closed or activities released with an amount) → PD and PM (To), PCM and Super Admin (CC).

Every notification is in the app only (header bell).
"""
import datetime as dt
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.core.access import can, department_of
from apps.core.currency import money_m
from apps.core.services import audit, department_team, global_with, head_office, team_with, tell
from apps.lookahead.models import CKEYS

from .models import Constraint, ConstraintLine, ConstraintRequest


def _st():
    from apps.core.models import SystemSetting
    return SystemSetting.get()


def not_ours_days():
    return _st().not_ours_days


def _link(c):
    return f"/p/{c.project.code}/constraints-management?c={c.id}"


def departments():
    from apps.core.departments import departments as active
    return active()


def pcm(p):
    """The project's PCM; when the project has none, the Super Admins (they hold every PCM permission on every project)."""
    return list(team_with(p, "manage_constraints")) or super_admins()


def pd(p):
    return list(team_with(p, "confirm_lookahead"))


def super_admins():
    return list(global_with("manage_constraints"))


def received_on(c):
    return c.assigned_at or c.created_at


def not_ours_until(c):
    return received_on(c) + dt.timedelta(days=not_ours_days())


def pending_request(c):
    return c.requests.filter(status="pending").select_related("requested_by").first()


def request_dict(r):
    return {"id": r.id, "kind": r.kind, "kind_label": r.get_kind_display(), "status": r.status, "status_label": r.get_status_display(),
            "department": r.department, "note": r.note, "requested_by": r.requested_by.full_name if r.requested_by else "", "requested_at": r.requested_at,
            "decision": r.decision, "decision_label": r.get_decision_display() if r.decision else "", "decision_note": r.decision_note,
            "to_department": r.to_department, "decided_by": r.decided_by.full_name if r.decided_by_id else "", "decided_at": r.decided_at}


def my_department(c, user, role):
    return department_of(user, c.project, role)


def can_request(c, user, role):
    return can(role, "request_closure") and c.is_open and bool(c.owner_party) and my_department(c, user, role) == c.owner_party


def can_escalate_overdue(c, user, role):
    t = timezone.localdate()
    return (can(role, "escalate_overdue") and c.is_open and c.required_by is not None and c.required_by < t
            and (user.department or "") == c.owner_party and c.escalation < 3)


def workflow_dict(c, user, role):
    """What this person may do with the constraint's requests (for the drawer)."""
    r = pending_request(c)
    t = timezone.now()
    out = {"pending": request_dict(r) if r else None, "requests": [request_dict(x) for x in c.requests.select_related("requested_by", "decided_by")[:20]],
           "my_department": my_department(c, user, role), "received_at": received_on(c), "not_ours_until": not_ours_until(c),
           "can_request": can_request(c, user, role) and r is None, "not_ours_open": t <= not_ours_until(c),
           "can_withdraw": r is not None and r.kind != "tasks" and can(role, "request_closure") and my_department(c, user, role) == r.department,
           "can_decide": can(role, "manage_constraints") and r is not None, "can_escalate_overdue": can_escalate_overdue(c, user, role),
           "departments": departments()}
    return out


# ------------------------------------------------------------------ requests (Site Department)
def submit(c, kind, data, user, role):
    if kind not in ("closure", "not_ours"):
        raise ValidationError("Unknown request.")
    if not can(role, "request_closure"):
        raise PermissionDenied("Only a Site Department member submits closure and Not Our Responsibility requests.")
    if not c.is_open:
        raise ValidationError("This constraint is closed.")
    dept = my_department(c, user, role)
    if not dept:
        raise PermissionDenied("Your project membership has no department — ask the system administrator to set it.")
    if dept != c.owner_party:
        raise PermissionDenied(f"This constraint is assigned to {c.owner_party or 'no department'}, not to {dept}.")
    if pending_request(c):
        raise ValidationError("A request on this constraint is already waiting for the PCM.")
    note = (data.get("note") or "").strip()
    if kind == "not_ours":
        if timezone.now() > not_ours_until(c):
            raise ValidationError(f"Not Our Responsibility can be requested within {not_ours_days()} days of receiving the constraint "
                                  f"(until {timezone.localtime(not_ours_until(c)):%d %b %Y %H:%M}).")
        if not note:
            raise ValidationError({"note": "Give the justification — why it is not your department's responsibility."})
    elif not note:
        raise ValidationError({"note": "Give the evidence that it is cleared — a reference, document, approval or inspection."})
    from .services import event
    with transaction.atomic():
        r = ConstraintRequest.objects.create(constraint=c, kind=kind, department=dept, note=note[:4000], requested_by=user)
        event(c, user, role, "Closure requested" if kind == "closure" else "Not Our Responsibility requested", note)
    p = c.project
    tell(pcm(p), pd(p), f"{p.code}: {c.number} — {r.get_kind_display().lower()} from {dept}", f"{c.title}: {note}", "warning", p, _link(c), actor=user)
    return r


def withdraw(c, data, user, role):
    r = pending_request(c)
    if not r:
        raise ValidationError("There is no request waiting on this constraint.")
    if not can(role, "request_closure") or my_department(c, user, role) != r.department:
        raise PermissionDenied("Only the department that submitted the request withdraws it.")
    from .services import event
    r.status, r.decided_by, r.decided_at, r.decision_note = "withdrawn", user, timezone.now(), (data.get("note") or "").strip()[:4000]
    r.save()
    event(c, user, role, f"{r.get_kind_display()} withdrawn", r.decision_note)
    p = c.project
    tell(pcm(p), pd(p), f"{p.code}: {c.number} — {r.get_kind_display().lower()} withdrawn by {r.department}", r.decision_note or c.title, "info", p, _link(c), actor=user)
    return r


# ------------------------------------------------------------------ decisions (PCM)
def _readiness(acts, status, user, role, why):
    """Readiness of the activities a constraint decision changes (applied at once, recorded in each activity's history)."""
    from apps.lookahead.models import Activity
    for a in acts:
        if a.status == status:
            continue
        old = a.status
        a.status = status
        if a.pending:
            a.pending = {f: v for f, v in a.pending.items() if f != "status"}
            a.approval = Activity.Approval.DRAFT if a.pending else Activity.Approval.APPROVED
        a.save()
        audit(a.project, user, role, "activity", a.pk, f"Readiness {status} — {why}", [{"field": "status", "label": "Readiness", "from": old, "to": status}])


def _open_acts(c):
    return [l.activity for l in c.lines.filter(status="open").select_related("activity__project")]


def _released_total(lines):
    return sum((l.released_v4w or 0 for l in lines), Decimal(0)), sum((l.released_v4m or 0 for l in lines), Decimal(0))


def revenue_release(c, lines, user=None):
    """Revenue release notification: PD and PM (To), PCM and Super Admin (CC)."""
    w, m = _released_total(lines)
    if not lines or (not w and not m):
        return 0
    p = c.project
    to = [*pd(p), *team_with(p, "confirm_no_issue")]
    return tell(to, [*pcm(p), *super_admins()], f"{p.code}: revenue released — {c.number}",
                f"{len(lines)} activit{'y' if len(lines) == 1 else 'ies'} released: {money_m(w)} (4-week) · {money_m(m)} (4-month). {c.title}", "success", p, _link(c),
                actor=user)


def revenue_release_sync(project, released, user=None):
    """Activities cleared in the look-ahead (synchronisation) with an amount: one revenue release notification per synchronisation."""
    w, m = _released_total(released)
    if not released or (not w and not m):
        return 0
    p = project
    n = len({l.activity_id for l in released})
    return tell([*pd(p), *team_with(p, "confirm_no_issue")], [*pcm(p), *super_admins()], f"{p.code}: revenue released — {n} activit{'y' if n == 1 else 'ies'} cleared",
                f"Cleared in the look-ahead: {money_m(w)} (4-week) · {money_m(m)} (4-month) across {len({l.constraint_id for l in released})} constraint(s).",
                "success", p, f"/p/{p.code}/constraints-management")


def _assign(c, dept, user, role, why, required_by=None):
    from .services import event
    old = c.owner_party
    ch = [{"field": "owner_party", "label": "Responsible department", "from": old, "to": dept}]
    c.owner_party, c.assigned_at = dept, timezone.now()
    if required_by:
        ch.append({"field": "required_by", "label": "Required clearance", "from": str(c.required_by or ""), "to": required_by.isoformat()})
        c.required_by, c.required_manual, c.required_source = required_by, True, "manual"
    c.save()
    event(c, user, role, why, "", ch)
    p = c.project
    tell([*department_team(p, dept)], [*head_office(dept)], f"{p.code}: {c.number} assigned to {dept}",
         f"{c.title}" + (f" — required by {c.required_by:%d %b %Y}" if c.required_by else ""), "warning", p, _link(c), actor=user)


def decide(c, data, user, role):
    if not can(role, "manage_constraints"):
        raise PermissionDenied("Only the Project Controls Manager decides requests.")
    r = pending_request(c)
    if not r:
        raise ValidationError("There is no request waiting on this constraint.")
    decision = data.get("decision")
    note = (data.get("note") or "").strip()
    to = (data.get("to_department") or "").strip()
    if r.kind == "tasks":
        return decide_tasks(c, r, data, user, role)
    allowed = ("no_issue", "uncontrolled", "controlled") if r.kind == "closure" else ("reassigned", "rejected")
    if decision not in allowed:
        raise ValidationError({"decision": "Choose a decision."})
    if decision in ("controlled", "reassigned"):
        if to not in departments():
            raise ValidationError({"to_department": "Choose the department it goes to."})
        if decision == "reassigned" and to == c.owner_party:
            raise ValidationError({"to_department": "Choose another department."})
    if decision == "rejected" and not note:
        raise ValidationError({"note": "Say why the request is rejected."})
    req = None
    if data.get("required_by"):
        try:
            req = dt.date.fromisoformat(str(data["required_by"]))
        except ValueError:
            raise ValidationError({"required_by": "Enter a valid date."})
        if req < timezone.localdate():
            raise ValidationError({"required_by": "The new action date cannot be in the past."})
    from .services import LINE_FIELDS, close_line, event, roll_up, today
    p = c.project
    released = []
    with transaction.atomic():
        r.status, r.decision, r.decision_note, r.to_department, r.decided_by, r.decided_at = "decided", decision, note[:4000], to, user, timezone.now()
        r.save()
        label = r.get_decision_display()
        if decision == "no_issue":
            ev = r.note + (f"\nPCM: {note}" if note else "")
            opn = list(c.lines.filter(status="open").select_related("activity"))
            ad = today()
            for l in opn:
                close_line(l, "constraint", ad, user, ev)
            ConstraintLine.objects.bulk_update(opn, LINE_FIELDS)
            c.status, c.evidence, c.actual_date, c.verified_by, c.verified_at, c.status_since = "closed", ev[:4000], ad, user, timezone.now(), timezone.now()
            c.save()
            event(c, user, role, "Closure approved — No Issue", ev, [{"field": "status", "label": "Status", "from": "Open", "to": "Closed"}])
            # the activities it released: the constraint is no longer ticked; with nothing else holding them they are No Issue
            k = c.column if c.source == "register" else None
            for l in opn:
                a = l.activity
                if k and getattr(a, f"c_{k}", False):
                    setattr(a, f"c_{k}", False)
                    setattr(a, f"d_{k}", None)
                    a.save()
                others = a.constraint_lines.filter(status="open").exclude(constraint=c).exists()
                ticks = any(getattr(a, f"c_{x}") for x in CKEYS)
                if not others and not ticks:
                    _readiness([a], "No Issue", user, role, f"{c.number} closed as No Issue")
            roll_up(c, user, role)
            released = opn
            from . import tasks as T
            T.cancel_open(c, user, role)
        elif decision == "uncontrolled":
            if c.source == "register":
                _readiness(_open_acts(c), "Uncontrolled", user, role, f"{c.number} reclassified as Uncontrollable")
            c.control = "Uncontrolled"
            c.save()
            event(c, user, role, "Closure request — reclassified as Uncontrollable", note,
                  [{"field": "control", "label": "Controllability", "from": "Controlled", "to": "Uncontrolled"}])
            roll_up(c, user, role)
        elif decision == "controlled":
            if c.source == "register":
                _readiness(_open_acts(c), "Controlled", user, role, f"{c.number} reclassified as Controllable")
            c.control = "Controlled"
            c.save()
            event(c, user, role, "Closure request — reclassified as Controllable", note)
            _assign(c, to, user, role, f"Transferred to {to}", req)
            roll_up(c, user, role)
        elif decision == "reassigned":
            event(c, user, role, "Not Our Responsibility accepted", note)
            _assign(c, to, user, role, f"Reassigned to {to}", req)
        else:
            event(c, user, role, "Not Our Responsibility rejected", note)
    # decision → the department that asked (To), PD (CC)
    tell([*([r.requested_by] if r.requested_by else []), *department_team(p, r.department)], pd(p),
         f"{p.code}: {c.number} — {r.get_kind_display().lower()} decided: {label}", note or c.title, "info", p, _link(c), actor=user)
    if released:
        revenue_release(c, released, user)
    return r


def decide_tasks(c, r, data, user, role):
    """A closure request sent by the constraint's completed tasks (6.17): the PCM confirms it — the constraint closes on the
    date the last task was completed, with the task evidence, and its work is released — or returns it to the department."""
    decision = data.get("decision")
    note = (data.get("note") or "").strip()
    if decision not in ("confirmed", "returned"):
        raise ValidationError({"decision": "Choose a decision."})
    if decision == "returned" and not note:
        raise ValidationError({"note": "Say what is missing — the department sees it on the task."})
    from . import tasks as T
    from .services import close_constraint, event
    p = c.project
    t = r.task
    with transaction.atomic():
        r.status, r.decision, r.decision_note, r.decided_by, r.decided_at = "decided", decision, note[:4000], user, timezone.now()
        r.save()
        if decision == "confirmed":
            done = c.tasks.filter(status="completed")
            ad = max((x.completed_date for x in done if x.completed_date), default=timezone.localdate())
            ev = "Task evidence — " + r.note + (f"\nPCM: {note}" if note else "")
            close_constraint(c, ev[:4000], ad, user, role, how="Closure confirmed by the PCM — tasks completed", from_task=t)
            for x in done:
                T._log(x, user, role, f"Closure confirmed by the PCM — {c.number} closed on {ad:%d %b %Y}", note)
        else:
            event(c, user, role, "Closure request returned to the department", note)
            if t is not None:
                T.returned(t, note, user, role)
    to = [*([t.assignee] if t is not None and t.assignee_id else []), *([r.requested_by] if r.requested_by else []), *department_team(p, r.department)]
    if decision == "confirmed":
        tell(to, pd(p), f"{p.code}: {c.number} closed — closure confirmed by the PCM", f"{c.title} · closed on {c.actual_date:%d %b %Y}"
             + (f" — {note}" if note else ""), "success", p, _link(c), actor=user)
    else:
        tell(to, pd(p), f"{p.code}: {c.number} — closure returned by the PCM", f"{note} · task {t.number if t else ''} reopened", "danger", p,
             f"/p/{p.code}/task-register?t={t.id}" if t else _link(c), actor=user)
    return r


# ------------------------------------------------------------------ escalations
def escalation_cc(c):
    """Escalation notifications: PCM and Super Admin (CC)."""
    return [*pcm(c.project), *super_admins()]


# ------------------------------------------------------------------ scheduled sweep
def reminders(today=None):
    """Reminders before the required date (Reference data → Workflow & reminders; default 7 and 1 days — the smallest is the
    final one, also to the Focal Point) and the overdue escalation notice — each once per constraint and required date."""
    from apps.core.access import constraint_q
    from apps.core.models import NoticeLog, Project
    t = today or timezone.localdate()
    st = _st()
    days, late = st.reminders, max(st.overdue_escalation_days, 0)
    final = min(days)
    out = {"r7": 0, "r1": 0, "overdue": 0}
    for p in Project.objects.filter(is_active=True):
        qs = (Constraint.objects.filter(project=p, status="open", required_by__isnull=False).exclude(owner_party__in=("", "Not assigned", "Multiple parties"))
              .filter(constraint_q(p)).filter(required_by__lte=t + dt.timedelta(days=max(days))).select_related("project"))
        for c in qs:
            left = (c.required_by - t).days
            if left < 0:
                if -left < late:
                    continue
                kind, step = "overdue1", None
            else:
                step = min((d for d in days if left <= d), default=None)       # the tightest reminder window it is in
                if step is None:
                    continue
                kind = "r1" if step == final else f"r{step}"
            key = f"{c.pk}|{c.required_by.isoformat()}"
            _, new = NoticeLog.objects.get_or_create(kind=kind if kind in ("overdue1", "r1") else kind[:20], key=key)
            if not new:
                continue
            dept = c.owner_party
            when = "today" if left == 0 else "tomorrow" if left == 1 else f"in {left} days"
            if kind == "overdue1":
                n = -left
                tell(head_office(dept, heads=True), [*head_office(dept), *pcm(p), *super_admins()],
                     f"{p.code}: {c.number} overdue {n} day{'s' if n != 1 else ''} — {dept}",
                     f"{c.title} — required by {c.required_by:%d %b %Y}. Follow up with the site team; escalate it if needed.", "danger", p, _link(c))
                out["overdue"] += 1
            elif kind == "r1":
                tell([*department_team(p, dept), *head_office(dept)], [], f"{p.code}: {c.number} due {when} — final reminder",
                     f"{c.title} — required by {c.required_by:%d %b %Y}", "danger", p, _link(c))
                out["r1"] += 1
            else:
                tell(department_team(p, dept), [], f"{p.code}: {c.number} due {when}", f"{c.title} — required by {c.required_by:%d %b %Y}", "warning", p, _link(c))
                out["r7"] += 1
    return out
