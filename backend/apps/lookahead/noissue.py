"""No Issue classification and look-ahead confirmation (6.14).

1. The PCM sends a look-ahead confirmation request: the PD confirms the look-ahead within one day, and every No Issue activity of
   the current 4-week / 4-month look-ahead not yet sent goes to the Project Manager (Awaiting PM, due in 24 hours).
2. The PM classifies each one as Confirmed or Not Confirmed. Not Confirmed needs notes and goes to the PCM and PD.
   Anything still Awaiting PM after 24 hours is Confirmed automatically (scheduled sweep).
3. The PCM or PD decides each Not Confirmed activity: return it to the PM for confirmation (another 24 hours), or classify it as
   a Controlled or Uncontrolled constraint, with the constraint, its action date and its details. The activity's readiness changes
   and the constraint appears in Constraints Management at the next synchronisation (run straight away).

Notifications are in the app only (header bell): To = expected to act, CC = for information.
"""
import datetime as dt

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.core.access import can, shown
from apps.core.services import audit, global_with, team_with, tell

from .models import CKEYS, CLABEL, COWNER, NI_FIELDS, Activity, LookaheadConfirmation, clear_ni

def _st():
    from apps.core.models import SystemSetting
    return SystemSetting.get()


def hours():
    """The PM's classification window (Reference data → Workflow & reminders; default 24)."""
    return _st().ni_confirm_hours
DECISIONS = ("confirmed", "not_confirmed")


def window_q():
    return Q(in_4w=True) | Q(in_4m=True)


def _link(p, extra=""):
    return f"/p/{p.code}/lookahead/no-issue{extra}"


def _w(n):
    return f"{n:,} activit{'y' if n == 1 else 'ies'}"


def _fmt(t):
    return timezone.localtime(t).strftime("%d %b %Y %H:%M")


def _save(a, *fields):
    a.save(update_fields=[f.removesuffix("_id") for f in fields] + ["updated_at"])


# ------------------------------------------------------------------ 1. confirmation request (PCM)
def request_confirmation(project, user, role, note=""):
    if not can(role, "request_confirmation"):
        raise PermissionDenied("Only the Project Controls Manager sends look-ahead confirmation requests.")
    now = timezone.now()
    due = now + dt.timedelta(hours=hours())
    pd_due = now + dt.timedelta(hours=_st().la_confirm_hours)
    with transaction.atomic():
        acts = list(shown(project, Activity).filter(window_q(), status="No Issue", ni_state=""))
        for a in acts:
            a.ni_state, a.ni_requested_at, a.ni_due = "pending", now, due
        Activity.objects.bulk_update(acts, ["ni_state", "ni_requested_at", "ni_due"], batch_size=1000)
        project.la_confirmations.filter(status="open").update(status="superseded")
        conf = LookaheadConfirmation.objects.create(project=project, requested_by=user, due_at=pd_due, note=(note or "").strip()[:2000], no_issue_sent=len(acts))
        audit(project, user, role, "project", project.pk, "Look-ahead confirmation requested",
              note=f"{_w(len(acts))} sent to the Project Manager; due {_fmt(due)} · PD confirmation due {_fmt(pd_due)}")
    p = project
    tell(team_with(p, "confirm_lookahead"), [], f"{p.code}: look-ahead confirmation request",
         f"Please review and confirm the look-ahead by {_fmt(pd_due)}." + (f" {note}" if note else ""), "warning", p, _link(p), actor=user)
    if acts:
        tell(team_with(p, "confirm_no_issue"), [], f"{p.code}: No Issue confirmation request — {_w(len(acts))}",
             f"Classify each as Confirmed or Not Confirmed by {_fmt(due)}." + (" Anything not classified by then is Confirmed automatically." if _st().ni_auto_confirm else ""),
             "warning", p, _link(p, "?confirmation=pending"), actor=user)
    return conf


def confirm_lookahead(project, user, role, note=""):
    if not can(role, "confirm_lookahead"):
        raise PermissionDenied("Only the Project Director confirms the look-ahead.")
    conf = project.la_confirmations.filter(status="open").first()
    if not conf:
        raise ValidationError("There is no look-ahead confirmation request waiting.")
    conf.status, conf.confirmed_by, conf.confirmed_at, conf.confirm_note = "confirmed", user, timezone.now(), (note or "").strip()[:2000]
    conf.save()
    audit(project, user, role, "project", project.pk, "Look-ahead confirmed", note=conf.confirm_note)
    p = project
    tell(team_with(p, "request_confirmation"), [], f"{p.code}: look-ahead confirmed by the PD", conf.confirm_note or f"Confirmed by {user.full_name}.",
         "success", p, _link(p), actor=user)
    return conf


# ------------------------------------------------------------------ 2. classification (PM)
def classify(project, acts, decision, note, user, role):
    """Returns (classified, skipped)."""
    if not can(role, "confirm_no_issue"):
        raise PermissionDenied("Only the Project Manager classifies No Issue activities.")
    if decision not in DECISIONS:
        raise ValidationError({"decision": "Choose Confirmed or Not Confirmed."})
    note = (note or "").strip()
    if decision == "not_confirmed" and not note:
        raise ValidationError({"note": "Explain why it is Not Confirmed — the PCM and PD review your notes."})
    now, n, skipped, nc = timezone.now(), 0, 0, []
    with transaction.atomic():
        for a in acts:
            if a.status != "No Issue" or a.ni_state not in ("", "pending"):
                skipped += 1
                continue
            a.ni_state, a.ni_confirmed, a.ni_confirmed_by, a.ni_confirmed_at, a.ni_auto = decision, decision == "confirmed", user, now, False
            a.ni_note = note[:4000] if decision == "not_confirmed" else ""
            _save(a, *NI_FIELDS)
            audit(project, user, role, "activity", a.pk, "No Issue confirmed" if decision == "confirmed" else "No Issue — Not Confirmed", note=a.ni_note)
            n += 1
            if decision == "not_confirmed":
                nc.append(a)
    if nc:
        p = project
        tell([*team_with(p, "manage_constraints"), *team_with(p, "confirm_lookahead")], [],
             f"{p.code}: {_w(len(nc))} Not Confirmed by the PM — review needed",
             f"{', '.join(a.activity_id for a in nc[:8])}{' …' if len(nc) > 8 else ''}: {note}", "warning", p, _link(p, "?confirmation=not_confirmed"), actor=user)
    return n, skipped


# ------------------------------------------------------------------ 3. review (PCM / PD)
def _set_column(a, k, on, date=None, remarks=None):
    setattr(a, f"c_{k}", on)
    setattr(a, f"d_{k}", date if on else None)
    if remarks is not None:
        setattr(a, f"r_{k}", remarks)


def review(project, acts, decision, data, user, role):
    """decision: return | classify. Returns (done, skipped, sync stats or None)."""
    if not can(role, "review_no_issue"):
        raise PermissionDenied("Only the PCM or the PD reviews Not Confirmed activities.")
    note = (data.get("note") or "").strip()
    now, n, skipped, done = timezone.now(), 0, 0, []
    if decision == "return":
        if not note:
            raise ValidationError({"note": "Say what the PM should check again."})
        due = now + dt.timedelta(hours=hours())
        with transaction.atomic():
            for a in acts:
                if a.status != "No Issue" or a.ni_state != "not_confirmed":
                    skipped += 1
                    continue
                a.ni_state, a.ni_confirmed, a.ni_confirmed_by, a.ni_confirmed_at = "pending", False, None, None
                a.ni_requested_at, a.ni_due, a.ni_review_note, a.ni_auto = now, due, note[:4000], False
                _save(a, *NI_FIELDS)
                audit(project, user, role, "activity", a.pk, "Returned to the PM for confirmation", note=note)
                done.append(a)
        if done:
            p = project
            tell(team_with(p, "confirm_no_issue"), team_with(p, "confirm_lookahead"),
                 f"{p.code}: {_w(len(done))} returned to you for confirmation",
                 f"{note} — classify by {_fmt(due)}" + ("; afterwards it is Confirmed automatically." if _st().ni_auto_confirm else "."), "warning", p, _link(p, "?confirmation=pending"), actor=user)
        return len(done), skipped, None
    if decision != "classify":
        raise ValidationError({"decision": "Choose Return for confirmation or Classify as a constraint."})
    control = data.get("control")
    k = data.get("column")
    errs = {}
    if control not in ("Controlled", "Uncontrolled"):
        errs["control"] = "Choose Controllable or Uncontrollable."
    if k not in CKEYS:
        errs["column"] = "Choose the constraint."
    try:
        ad = dt.date.fromisoformat(str(data.get("action_date") or ""))
    except ValueError:
        ad = None
        errs["action_date"] = "Set the required action date."
    if ad and ad < timezone.localdate():
        errs["action_date"] = "The action date cannot be in the past."
    if not note:
        errs["note"] = "Describe the constraint (its details are kept as the constraint's remarks)."
    if errs:
        raise ValidationError(errs)
    with transaction.atomic():
        for a in acts:
            if a.status != "No Issue" or a.ni_state != "not_confirmed":
                skipped += 1
                continue
            was = a.ni_note
            a.status = control
            _set_column(a, k, True, ad, note[:2000])
            clear_ni(a)
            if a.pending:       # drafts on the fields just decided no longer apply
                a.pending = {f: v for f, v in a.pending.items() if f not in ("status", f"c_{k}", f"d_{k}", f"r_{k}")}
                a.approval = Activity.Approval.DRAFT if a.pending else Activity.Approval.APPROVED
            a.save()
            audit(project, user, role, "activity", a.pk, f"Classified as {control} — {CLABEL[k]}",
                  [{"field": "status", "label": "Readiness", "from": "No Issue", "to": control},
                   {"field": f"d_{k}", "label": f"Action date for {CLABEL[k]}", "from": "", "to": ad.isoformat()}], note=f"PM notes: {was}\n{note}")
            done.append(a)
    stats = None
    if done:
        from apps.controls.services import sync_all
        stats = sync_all(project, user, role)
        from apps.core.services import department_team
        p, dept = project, COWNER[k]
        tell([*team_with(p, "confirm_no_issue"), *department_team(p, dept)], [*team_with(p, "confirm_lookahead"), *global_with("manage_constraints")],
             f"{p.code}: {_w(len(done))} classified as {'Controllable' if control == 'Controlled' else 'Uncontrollable'} — {CLABEL[k]}",
             f"{dept} · action date {ad:%d %b %Y}: {note}", "info", p, f"/p/{p.code}/constraints-management?owner_party={dept}", actor=user)
    return len(done), skipped, stats


# ------------------------------------------------------------------ scheduled sweep
def auto_confirm(now=None):
    """Awaiting PM for more than 24 hours → Confirmed automatically. Returns how many."""
    now = now or timezone.now()
    from apps.core.models import Project
    total = 0
    if not _st().ni_auto_confirm:
        return 0
    for p in Project.objects.filter(is_active=True):
        acts = list(p.activities.filter(status="No Issue", ni_state="pending", ni_due__lte=now))
        if not acts:
            continue
        with transaction.atomic():
            for a in acts:
                a.ni_state, a.ni_confirmed, a.ni_confirmed_by, a.ni_confirmed_at, a.ni_auto = "confirmed", True, None, now, True
            Activity.objects.bulk_update(acts, ["ni_state", "ni_confirmed", "ni_confirmed_by", "ni_confirmed_at", "ni_auto"], batch_size=1000)
            audit(p, None, "", "project", p.pk, "No Issue confirmed automatically", note=f"{_w(len(acts))} not classified by the deadline")
        tell(team_with(p, "confirm_no_issue"), team_with(p, "request_confirmation"), f"{p.code}: {_w(len(acts))} confirmed automatically",
             "Not classified by the deadline of the request, so they are Confirmed.", "info", p, _link(p, "?confirmation=auto"))
        total += len(acts)
    return total


def lookahead_overdue(now=None):
    """Look-ahead confirmation requests the PD has not confirmed within one day: one notice each (PD To, PCM CC)."""
    from apps.core.models import NoticeLog
    now = now or timezone.now()
    n = 0
    for conf in LookaheadConfirmation.objects.filter(status="open", due_at__lte=now, project__is_active=True).select_related("project"):
        _, new = NoticeLog.objects.get_or_create(kind="la_overdue", key=str(conf.pk))
        if not new:
            continue
        p = conf.project
        tell(team_with(p, "confirm_lookahead"), team_with(p, "request_confirmation"), f"{p.code}: look-ahead confirmation overdue",
             f"Requested {_fmt(conf.requested_at)}, due {_fmt(conf.due_at)}.", "danger", p, _link(p))
        n += 1
    return n


# ------------------------------------------------------------------ page data
def summary(project, role):
    qs = shown(project, Activity).filter(status="No Issue")
    from django.db.models import Count, Min
    c = qs.aggregate(total=Count("id"), not_requested=Count("id", filter=Q(ni_state="")), pending=Count("id", filter=Q(ni_state="pending")),
                     confirmed=Count("id", filter=Q(ni_state="confirmed")), auto=Count("id", filter=Q(ni_state="confirmed", ni_auto=True)),
                     not_confirmed=Count("id", filter=Q(ni_state="not_confirmed")), next_due=Min("ni_due", filter=Q(ni_state="pending")),
                     to_send=Count("id", filter=Q(ni_state="") & window_q()))
    conf = None if getattr(project, "is_portfolio", False) else project.la_confirmations.select_related("requested_by", "confirmed_by").first()
    now = timezone.now()
    return {**c, "share": round(c["confirmed"] / c["total"], 4) if c["total"] else None, "hours": hours(), "pd_hours": _st().la_confirm_hours, "auto_confirm": _st().ni_auto_confirm,
            "request": {"id": conf.pk, "status": conf.status, "status_label": conf.get_status_display(), "requested_by": conf.requested_by.full_name if conf.requested_by else "",
                        "requested_at": conf.requested_at, "due_at": conf.due_at, "overdue": conf.status == "open" and conf.due_at < now, "note": conf.note,
                        "no_issue_sent": conf.no_issue_sent, "confirmed_by": conf.confirmed_by.full_name if conf.confirmed_by else "",
                        "confirmed_at": conf.confirmed_at, "confirm_note": conf.confirm_note} if conf else None,
            "can": {k: can(role, k) for k in ("request_confirmation", "confirm_lookahead", "confirm_no_issue", "review_no_issue")},
            "columns": [{"key": k, "label": CLABEL[k], "department": COWNER[k]} for k in CKEYS]}
