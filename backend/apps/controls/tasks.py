"""Clearance Task Register (6.16, 6.17; formerly the Task register, then the Clearance Action Plan) — the operational work that clears constraints.

* The constraint's **responsible department** (a Site Department member of that department, permission ``manage_tasks``)
  creates the tasks of its own constraints — one at a time or one for every open constraint of the department without one —
  and assigns each to one of the department's people, with a start date, an end (due) date on or before the constraint's
  action date, a priority and a description.
* A task can be divided into **subtasks**, each given to one person of the project team with its own dates (inside the task's
  dates) and weight. The task's progress is then the weighted average of its subtasks.
* The assignee (or the department) updates the progress. At 100 % the task is completed with a completion date and the
  evidence. When the constraint's last open task is completed, a **closure request** goes to the PCM; the constraint is not
  closed until the PCM confirms it (closed on the task completion date, work released) — or the PCM returns it and the task
  goes back to the department.
* Closing a constraint any other way cancels its open tasks.

Notifications (in the app, and e-mail once switched on): task assigned → assignee (To), PCM (CC); subtask assigned → its
assignee (To), task assignee (CC); closure request → PCM (To), PD (CC); confirmed / returned → task assignee and department
(To), PD (CC); due tomorrow and overdue → assignee (To), PCM (CC).
"""
import datetime as dt

from django.db import transaction
from django.db.models import Count, Max, Q
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.core.access import can, department_of
from apps.core.services import audit, department_team, team_with, tell

from .models import ConstraintRequest, ConstraintTask, SubTask, TaskUpdate

OPEN = ("open", "in_progress")
UNSET = ("", "Not assigned", "Multiple parties")


def _link(t):
    return f"/p/{t.project.code}/task-register?t={t.id}"


def _date(v, field):
    if v in (None, ""):
        return None
    try:
        return dt.date.fromisoformat(str(v)[:10])
    except ValueError:
        raise ValidationError({field: "Enter a valid date."})


def today():
    return timezone.localdate()


def next_number(project):
    last = ConstraintTask.objects.filter(project=project).order_by("-id").values_list("number", flat=True).first()
    n = int(last.split("-")[-1]) + 1 if last and last.split("-")[-1].isdigit() else 1
    while ConstraintTask.objects.filter(project=project, number=f"T-{n:04d}").exists():
        n += 1
    return f"T-{n:04d}"


# ------------------------------------------------------------------ who may do what
def my_department(user, project, role):
    return department_of(user, project, role)


def can_create(c, user, role):
    """The constraint's responsible department only."""
    return (can(role, "manage_tasks") and c.is_open and c.owner_party not in UNSET
            and my_department(user, c.project, role) == c.owner_party)


def can_manage(t, user, role):
    """Edit, reassign, cancel and divide a task: the department that owns it."""
    return t.is_open and can(role, "manage_tasks") and bool(t.department) and my_department(user, t.project, role) == t.department


def can_update(t, user, role):
    """Progress and completion: the assignee, a member of the task's department, the department's task managers."""
    if not t.is_open:
        return False
    if can_manage(t, user, role) or (t.assignee_id and t.assignee_id == user.id):
        return True
    return can(role, "update_tasks") and bool(t.department) and my_department(user, t.project, role) == t.department


def can_split(t, user, role):
    """Add subtasks: the department's task managers and the task's assignee (to distribute the work)."""
    return t.is_open and (can_manage(t, user, role) or (t.assignee_id and t.assignee_id == user.id))


def can_update_sub(s, user, role):
    return s.is_open and s.task.is_open and ((s.assignee_id and s.assignee_id == user.id) or can_update(s.task, user, role))


def candidates(project, department=""):
    """People who can be assigned: the department's members on the project (task), then the rest of the team (subtasks)."""
    from apps.accounts.models import User
    dept = list(department_team(project, department)) if department else []
    ids = {u.id for u in dept}
    rest = [u for u in User.objects.filter(memberships__project=project, is_active=True).distinct().order_by("full_name") if u.id not in ids]
    return dept, rest


def _log(t, user, role, action, note="", p0=None, p1=None, changes=None, sub=None):
    TaskUpdate.objects.create(task=t, subtask=sub, user=user, role=role or "", action=action, note=(note or "")[:4000], progress_from=p0, progress_to=p1,
                              changes=changes or [])


def _pcm(p):
    from . import workflow as wf
    return wf.pcm(p)


def _pd(p):
    from . import workflow as wf
    return wf.pd(p)


# ------------------------------------------------------------------ validation
def _check_task_dates(c, start, due):
    """Start ≤ end ≤ the constraint's action date; the end not in the past."""
    ad = c.required_by
    if not due:
        raise ValidationError({"due_date": "Enter the end date."})
    if ad is None:
        raise ValidationError({"due_date": f"{c.number} has no action date yet — the task must end on or before it. The PCM sets the constraint's "
                                           "required clearance date first."})
    if due > ad:
        raise ValidationError({"due_date": f"The end date must be on or before the constraint's action date ({ad:%d %b %Y})."})
    if ad < today():
        raise ValidationError({"due_date": f"The action date of {c.number} ({ad:%d %b %Y}) has passed — the PCM updates it before the work is planned."})
    if due < today():
        raise ValidationError({"due_date": "The end date cannot be in the past."})
    if start and due < start:
        raise ValidationError({"due_date": "The end date cannot be before the start date."})


def _check_sub_dates(t, start, due):
    if not due:
        raise ValidationError({"due_date": "Enter the end date."})
    if t.due_date and due > t.due_date:
        raise ValidationError({"due_date": f"The subtask must end on or before the task's end date ({t.due_date:%d %b %Y})."})
    if t.start_date and start and start < t.start_date:
        raise ValidationError({"start_date": f"The subtask cannot start before the task ({t.start_date:%d %b %Y})."})
    if start and due < start:
        raise ValidationError({"due_date": "The end date cannot be before the start date."})


def _member(project, uid, field="assignee"):
    if uid in (None, "", 0):
        return None
    from apps.accounts.models import User
    u = User.objects.filter(pk=uid, is_active=True, memberships__project=project).first()
    if not u:
        raise ValidationError({field: "Choose a member of the project team."})
    return u


def _dept_member(project, department, uid):
    """The task's assignee: a person of the responsible department."""
    u = _member(project, uid)
    if u and not department_team(project, department).filter(pk=u.pk).exists():
        raise ValidationError({"assignee": f"Choose a person of {department} — the department responsible for the constraint."})
    return u


def _priority(v, default="Medium"):
    pr = v or default
    if pr not in dict(ConstraintTask.PRIORITY):
        raise ValidationError({"priority": "Choose a priority."})
    return pr


# ------------------------------------------------------------------ tasks
def create(c, data, user, role, notify_people=True):
    if not can(role, "manage_tasks"):
        raise PermissionDenied("Tasks are created by the department responsible for the constraint.")
    if not c.is_open:
        raise ValidationError("This constraint is closed — it needs no task.")
    if c.owner_party in UNSET:
        raise ValidationError(f"{c.number} has no responsible department yet — the PCM assigns it first.")
    if my_department(user, c.project, role) != c.owner_party:
        raise PermissionDenied(f"{c.number} is the responsibility of {c.owner_party} — only that department creates its tasks.")
    title = (data.get("title") or "").strip() or f"Clear {c.number}: {c.title}"[:300]
    start = _date(data.get("start_date"), "start_date") or today()
    due = _date(data.get("due_date"), "due_date") or c.required_by
    _check_task_dates(c, start, due)
    a = _dept_member(c.project, c.owner_party, data.get("assignee"))
    pr = _priority(data.get("priority"), c.priority if c.priority in dict(ConstraintTask.PRIORITY) else "Medium")
    with transaction.atomic():
        t = ConstraintTask.objects.create(project=c.project, constraint=c, number=next_number(c.project), title=title[:300],
                                          description=(data.get("description") or "").strip()[:4000], department=c.owner_party, assignee=a, priority=pr,
                                          start_date=start, due_date=due, created_by=user)
        _log(t, user, role, "Task created" + (f" and assigned to {a.full_name}" if a else ""), t.description)
        from .services import event
        event(c, user, role, f"Task {t.number} created", f"{t.title}" + (f" — {a.full_name}" if a else "") + f", ends {due:%d %b %Y}")
        audit(c.project, user, role, "task", t.pk, "Task created", note=t.title)
    if notify_people and a:
        _tell_assigned(t, user)
    return t


def _tell_assigned(t, user):
    p = t.project
    body = f"{t.title} — ends {t.due_date:%d %b %Y} · {t.constraint.number}"
    tell([t.assignee], [], f"{p.code}: task {t.number} assigned to you", body, "warning", p, _link(t), actor=user)
    tell([], [u for u in _pcm(p) if u.pk != t.assignee_id], f"{p.code}: task {t.number} assigned to {t.assignee.full_name} ({t.department})", body, "info", p,
         _link(t), actor=user)


def create_many(project, constraints, data, user, role):
    """One task for each open constraint of the person's department that has no open task and has a usable action date.
    Returns (created, skipped)."""
    if not can(role, "manage_tasks"):
        raise PermissionDenied("Tasks are created by the department responsible for the constraint.")
    dept = my_department(user, project, role)
    made, skipped = [], 0
    for c in constraints:
        if (not c.is_open or c.owner_party != dept or c.tasks.filter(status__in=OPEN).exists() or not c.required_by or c.required_by < today()):
            skipped += 1
            continue
        d = {k: v for k, v in data.items() if k in ("start_date", "priority")}
        made.append(create(c, d, user, role, notify_people=False))
    return made, skipped


def update(t, data, user, role):
    """Edit by the department: title, description, priority, dates, assignee."""
    if not can_manage(t, user, role):
        raise PermissionDenied("Only the department responsible for the task changes it." if t.is_open else "This task is closed.")
    ch, notify_new = [], None
    for f, label in (("title", "Title"), ("description", "Description"), ("priority", "Priority")):
        if f in data:
            v = (data.get(f) or "").strip()
            if f == "title" and not v:
                raise ValidationError({"title": "Enter the task."})
            if f == "priority":
                _priority(v)
            if v != getattr(t, f):
                ch.append({"field": f, "label": label, "from": getattr(t, f), "to": v})
                setattr(t, f, v)
    for f, label in (("start_date", "Start"), ("due_date", "End")):
        if f in data:
            v = _date(data[f], f)
            if v != getattr(t, f):
                ch.append({"field": f, "label": label, "from": str(getattr(t, f) or ""), "to": str(v or "")})
                setattr(t, f, v)
    if any(x["field"] in ("start_date", "due_date") for x in ch):
        _check_task_dates(t.constraint, t.start_date, t.due_date)
        late = t.subtasks.filter(status__in=OPEN, due_date__gt=t.due_date)
        if late.exists():
            raise ValidationError({"due_date": f"Subtask {late.first().number} ends after this date — change it first."})
    if "assignee" in data:
        a = _dept_member(t.project, t.department, data["assignee"])
        if (a.id if a else None) != t.assignee_id:
            ch.append({"field": "assignee", "label": "Assignee", "from": t.assignee.full_name if t.assignee_id else "", "to": a.full_name if a else ""})
            t.assignee = a
            notify_new = a
    if ch:
        t.save()
        _log(t, user, role, "Reassigned" if notify_new else "Task updated", "", changes=ch)
    if notify_new:
        _tell_assigned(t, user)
    return t


def active_subs(t):
    return t.subtasks.exclude(status="cancelled")


def rollup(t):
    """The task's progress from its subtasks (weighted average); completion stays with the task's assignee."""
    subs = list(active_subs(t))
    if not subs:
        return t
    w = sum(s.weight for s in subs) or 1
    pct = round(sum(s.weight * s.progress for s in subs) / w)
    status = "in_progress" if pct > 0 or any(s.status != "open" for s in subs) else "open"
    if (pct, status) != (t.progress, t.status):
        t.progress, t.status = pct, status
        t.save(update_fields=["progress", "status", "updated_at"])
    return t


def _completion(data, start, c, note_msg, floor=None):
    note = (data.get("note") or "").strip()
    if not note:
        raise ValidationError({"note": note_msg})
    cd = _date(data.get("completed_date"), "completed_date") or today()
    if cd > today():
        raise ValidationError({"completed_date": "The completion date cannot be in the future."})
    if start and cd < start:
        raise ValidationError({"completed_date": f"The completion date cannot be before the start ({start:%d %b %Y})."})
    if cd < c.date_identified:
        raise ValidationError({"completed_date": f"The completion date cannot be before the constraint was identified ({c.date_identified:%d %b %Y})."})
    if floor and cd < floor:
        raise ValidationError({"completed_date": f"The completion date cannot be before the last subtask was completed ({floor:%d %b %Y})."})
    return cd, note


def progress(t, data, user, role):
    """Progress update by the assignee / department. 100 % completes the task (completion date and evidence) and, for the
    constraint's last open task, sends the closure request to the PCM."""
    if not can_update(t, user, role):
        raise PermissionDenied("Only the assignee or the responsible department updates this task." if t.is_open else "This task is closed.")
    try:
        pct = int(data.get("progress"))
    except (TypeError, ValueError):
        raise ValidationError({"progress": "Enter the progress from 0 to 100 %."})
    if not 0 <= pct <= 100:
        raise ValidationError({"progress": "Enter the progress from 0 to 100 %."})
    note = (data.get("note") or "").strip()
    old = t.progress
    subs = list(active_subs(t))
    if pct == 100:
        if any(s.is_open for s in subs):
            n = sum(1 for s in subs if s.is_open)
            raise ValidationError({"progress": f"{n} subtask{'s are' if n > 1 else ' is'} not completed yet — the task is completed after its subtasks."})
        floor = max((s.completed_date for s in subs if s.completed_date), default=None)
        cd, note = _completion(data, t.start_date, t.constraint, "Describe what was done — it is the evidence the PCM reviews for the closure.", floor)
        return complete(t, old, cd, note, user, role)
    if subs:
        raise ValidationError({"progress": "This task's progress comes from its subtasks — update the subtasks."})
    if not note and pct == old:
        raise ValidationError({"note": "Change the progress or add a note."})
    t.progress = pct
    t.status = "in_progress" if pct > 0 or t.status == "in_progress" else "open"
    t.save(update_fields=["progress", "status", "updated_at"])
    _log(t, user, role, f"Progress {old}% → {pct}%" if pct != old else "Note added", note, old, pct)
    return t


def complete(t, old, cd, note, user, role):
    from .services import event
    from . import workflow as wf
    c = t.constraint
    others = c.tasks.exclude(pk=t.pk).filter(status__in=OPEN)
    last = c.is_open and not others.exists()
    pend = wf.pending_request(c)
    if last and pend:
        raise ValidationError(f"A {pend.get_kind_display().lower()} on {c.number} is already waiting for the PCM — complete the task after it is decided.")
    p = t.project
    req = None
    with transaction.atomic():
        t.progress, t.status, t.completed_date, t.completed_by, t.completion_note = 100, "completed", cd, user, note[:4000]
        t.save()
        _log(t, user, role, f"Completed (100%) on {cd:%d %b %Y}", note, old, 100)
        event(c, user, role, f"Task {t.number} completed", f"{note} — completed {cd:%d %b %Y} by {user.full_name}")
        audit(p, user, role, "task", t.pk, "Task completed", note=note)
        if last:
            done = c.tasks.filter(status="completed").order_by("completed_date", "id")
            ev = "; ".join(f"{x.number} ({x.completed_date:%d %b %Y}): {x.completion_note}" for x in done)
            req = ConstraintRequest.objects.create(constraint=c, kind="tasks", department=t.department or c.owner_party, note=ev[:4000],
                                                   requested_by=user, task=t)
            _log(t, user, role, "Closure request sent to the PCM", "")
            event(c, user, role, "Closure requested — tasks completed", ev)
    if req:
        tell([*_pcm(p)], [*_pd(p)], f"{p.code}: {c.number} — closure request, tasks completed ({t.department})",
             f"{c.title}: {t.number} completed {cd:%d %b %Y}. Confirm the closure or return it to the department.", "warning", p,
             f"/p/{p.code}/constraints-management?c={c.id}", actor=user)
    else:
        tell([*_pcm(p)], [], f"{p.code}: task {t.number} completed", f"{t.title} · completed {cd:%d %b %Y}; "
             f"{others.count()} task(s) of {c.number} still open", "info", p, _link(t), actor=user)
    t.closure_requested = bool(req)
    return t


def returned(t, note, user, role):
    """The PCM returned the closure request: the task goes back to the department at the progress it had before completion."""
    before = t.updates.filter(progress_to=100, subtask__isnull=True).order_by("-at", "-id").values_list("progress_from", flat=True).first()
    t.status, t.completed_date, t.completed_by = "in_progress", None, None
    t.progress = before if before is not None and before < 100 else 0
    t.save()
    _log(t, user, role, "Closure returned by the PCM — task reopened", note, 100, t.progress)
    if active_subs(t).exists():
        rollup(t)


def cancel(t, data, user, role):
    if not can_manage(t, user, role):
        raise PermissionDenied("Only the department responsible for the task cancels it." if t.is_open else "This task is already closed.")
    note = (data.get("note") or "").strip()
    if not note:
        raise ValidationError({"note": "Say why the task is cancelled."})
    t.status = "cancelled"
    t.save(update_fields=["status", "updated_at"])
    t.subtasks.filter(status__in=OPEN).update(status="cancelled")
    _log(t, user, role, "Cancelled", note)
    if t.assignee_id:
        tell([t.assignee], [], f"{t.project.code}: task {t.number} cancelled", note, "info", t.project, _link(t), actor=user)
    return t


def cancel_open(c, user, role, exclude=None):
    """The constraint closed another way: its open tasks are no longer needed."""
    for t in c.tasks.filter(status__in=OPEN).exclude(pk=getattr(exclude, "pk", None)):
        t.status = "cancelled"
        t.save(update_fields=["status", "updated_at"])
        t.subtasks.filter(status__in=OPEN).update(status="cancelled")
        _log(t, user, role, "Cancelled — the constraint was closed", c.evidence[:500])


# ------------------------------------------------------------------ subtasks
def add_subtask(t, data, user, role):
    if not can_split(t, user, role):
        raise PermissionDenied("The task's assignee or its department divides it into subtasks." if t.is_open else "This task is closed.")
    title = (data.get("title") or "").strip()
    if not title:
        raise ValidationError({"title": "Enter the subtask."})
    start = _date(data.get("start_date"), "start_date") or max(t.start_date or today(), today())
    due = _date(data.get("due_date"), "due_date")
    _check_sub_dates(t, start, due)
    a = _member(t.project, data.get("assignee"))
    if not a:
        raise ValidationError({"assignee": "Choose who does this part of the work."})
    try:
        w = int(data.get("weight") or 1)
    except (TypeError, ValueError):
        w = 0
    if not 1 <= w <= 100:
        raise ValidationError({"weight": "Enter a weight from 1 to 100."})
    first = not active_subs(t).exists()
    with transaction.atomic():
        seq = (t.subtasks.aggregate(m=Max("seq"))["m"] or 0) + 1
        s = SubTask.objects.create(task=t, seq=seq, title=title[:300], description=(data.get("description") or "").strip()[:4000], assignee=a,
                                   start_date=start, due_date=due, weight=w, created_by=user)
        if first and t.progress:
            # the task's own progress so far is not lost: the first subtask starts from it
            s.progress, s.status = t.progress, "in_progress"
            s.save(update_fields=["progress", "status"])
        _log(t, user, role, f"Subtask {s.number} added — {a.full_name}", f"{s.title} · ends {due:%d %b %Y} · weight {w}", sub=s)
        rollup(t)
    body = f"{s.title} — ends {due:%d %b %Y} · task {t.number} · {t.constraint.number}"
    tell([a], [], f"{t.project.code}: subtask {s.number} assigned to you", body, "warning", t.project, _link(t), actor=user)
    if t.assignee_id and t.assignee_id != a.id:
        tell([], [t.assignee], f"{t.project.code}: subtask {s.number} assigned to {a.full_name}", body, "info", t.project, _link(t), actor=user)
    return s


def update_subtask(s, data, user, role):
    """Progress of a subtask (its assignee, the task's assignee, the department); edit / cancel by whoever divides the task."""
    t = s.task
    if data.get("action") == "cancel" or any(k in data for k in ("title", "due_date", "start_date", "assignee", "weight")):
        if not can_split(t, user, role) or not s.is_open:
            raise PermissionDenied("The task's assignee or its department changes the subtasks.")
        if data.get("action") == "cancel":
            note = (data.get("note") or "").strip()
            if not note:
                raise ValidationError({"note": "Say why the subtask is cancelled."})
            s.status = "cancelled"
            s.save(update_fields=["status", "updated_at"])
            _log(t, user, role, f"Subtask {s.number} cancelled", note, sub=s)
            rollup(t)
            return s
        ch = []
        if "title" in data:
            v = (data.get("title") or "").strip()
            if not v:
                raise ValidationError({"title": "Enter the subtask."})
            if v != s.title:
                ch.append({"field": "title", "label": "Title", "from": s.title, "to": v})
                s.title = v[:300]
        for f, label in (("start_date", "Start"), ("due_date", "End")):
            if f in data:
                v = _date(data[f], f)
                if v != getattr(s, f):
                    ch.append({"field": f, "label": label, "from": str(getattr(s, f) or ""), "to": str(v or "")})
                    setattr(s, f, v)
        _check_sub_dates(t, s.start_date, s.due_date)
        if "weight" in data:
            try:
                w = int(data["weight"])
            except (TypeError, ValueError):
                w = 0
            if not 1 <= w <= 100:
                raise ValidationError({"weight": "Enter a weight from 1 to 100."})
            if w != s.weight:
                ch.append({"field": "weight", "label": "Weight", "from": s.weight, "to": w})
                s.weight = w
        new = None
        if "assignee" in data:
            a = _member(t.project, data["assignee"])
            if not a:
                raise ValidationError({"assignee": "Choose who does this part of the work."})
            if a.id != s.assignee_id:
                ch.append({"field": "assignee", "label": "Assignee", "from": s.assignee.full_name if s.assignee_id else "", "to": a.full_name})
                s.assignee, new = a, a
        if ch:
            s.save()
            _log(t, user, role, f"Subtask {s.number} updated", "", changes=ch, sub=s)
            rollup(t)
        if new and new.id != user.id:
            tell([new], [], f"{t.project.code}: subtask {s.number} assigned to you", f"{s.title} — ends {s.due_date:%d %b %Y} · task {t.number}", "warning",
                 t.project, _link(t), actor=user)
        return s
    if not can_update_sub(s, user, role):
        raise PermissionDenied("Only the subtask's assignee, the task's assignee or the department updates it." if s.is_open else "This subtask is closed.")
    try:
        pct = int(data.get("progress"))
    except (TypeError, ValueError):
        raise ValidationError({"progress": "Enter the progress from 0 to 100 %."})
    if not 0 <= pct <= 100:
        raise ValidationError({"progress": "Enter the progress from 0 to 100 %."})
    old = s.progress
    with transaction.atomic():
        if pct == 100:
            cd, note = _completion(data, s.start_date, t.constraint, "Describe what was done for this subtask.")
            s.progress, s.status, s.completed_date, s.completed_by, s.completion_note = 100, "completed", cd, user, note[:4000]
            s.save()
            _log(t, user, role, f"Subtask {s.number} completed on {cd:%d %b %Y}", note, old, 100, sub=s)
        else:
            note = (data.get("note") or "").strip()
            if not note and pct == old:
                raise ValidationError({"note": "Change the progress or add a note."})
            s.progress = pct
            s.status = "in_progress" if pct > 0 or s.status == "in_progress" else "open"
            s.save(update_fields=["progress", "status", "updated_at"])
            _log(t, user, role, f"Subtask {s.number}: {old}% → {pct}%" if pct != old else f"Subtask {s.number}: note added", note, old, pct, sub=s)
        rollup(t)
    if pct == 100 and t.assignee_id and t.assignee_id != user.id:
        left = active_subs(t).filter(status__in=OPEN).count()
        tell([t.assignee], [], f"{t.project.code}: subtask {s.number} completed",
             f"{s.title}" + (f" — {left} subtask(s) of {t.number} still open" if left else f" — every subtask of {t.number} is completed: complete the task"),
             "success" if not left else "info", t.project, _link(t), actor=user)
    return s


# ------------------------------------------------------------------ reminders
def reminders(now_date=None):
    """Due tomorrow / overdue tasks and subtasks: one notice each (assignee To, PCM CC for tasks)."""
    from apps.core.models import NoticeLog
    t0 = now_date or today()
    n = 0
    for t in ConstraintTask.objects.filter(status__in=OPEN, due_date__isnull=False, due_date__lte=t0 + dt.timedelta(days=1), project__is_active=True,
                                           assignee__isnull=False).select_related("project", "assignee", "constraint"):
        kind = "task_due" if t.due_date >= t0 else "task_late"
        _, new = NoticeLog.objects.get_or_create(kind=kind, key=f"{t.pk}|{t.due_date.isoformat()}")
        if not new:
            continue
        p = t.project
        when = "today" if t.due_date == t0 else "tomorrow" if t.due_date > t0 else f"overdue since {t.due_date:%d %b %Y}"
        tell([t.assignee], _pcm(p), f"{p.code}: task {t.number} {'due ' + when if t.due_date >= t0 else when}", f"{t.title} · {t.progress}% done",
             "danger" if t.due_date < t0 else "warning", p, _link(t))
        n += 1
    for s in SubTask.objects.filter(status__in=OPEN, task__status__in=OPEN, due_date__isnull=False, due_date__lte=t0 + dt.timedelta(days=1),
                                    task__project__is_active=True, assignee__isnull=False).select_related("task__project", "task__assignee", "assignee"):
        kind = "sub_due" if s.due_date >= t0 else "sub_late"
        _, new = NoticeLog.objects.get_or_create(kind=kind, key=f"{s.pk}|{s.due_date.isoformat()}")
        if not new:
            continue
        t, p = s.task, s.task.project
        when = "today" if s.due_date == t0 else "tomorrow" if s.due_date > t0 else f"overdue since {s.due_date:%d %b %Y}"
        tell([s.assignee], [*([t.assignee] if t.assignee_id and t.assignee_id != s.assignee_id else [])],
             f"{p.code}: subtask {s.number} {'due ' + when if s.due_date >= t0 else when}", f"{s.title} · {s.progress}% done",
             "danger" if s.due_date < t0 else "warning", p, _link(t))
        n += 1
    return n


# ------------------------------------------------------------------ serialisation
def constraint_facts(c):
    """The constraint's key figures for the people working on its tasks: activities, amounts, action date (6.17.1)."""
    from django.db.models import Sum
    t0 = today()
    x = c.lines.aggregate(n=Count("id"), open=Count("id", filter=Q(status="open")), crit=Count("id", filter=Q(status="open", activity__critical=True)),
                          rw=Sum("released_v4w"), rm=Sum("released_v4m"))
    from .services import column_label
    return {"id": c.id, "number": c.number, "title": c.title, "status": c.status, "category": c.category,
            "column_label": column_label(c.column) if c.source == "register" else "Raised by the team", "control": c.control, "priority": c.priority,
            "critical": c.critical, "owner_party": c.owner_party, "schedule": c.schedule, "date_identified": c.date_identified, "need_date": c.need_date,
            "required_by": c.required_by, "actual_date": c.actual_date,
            "days_to_action": (c.required_by - t0).days if c.required_by and c.is_open else None,
            "n_activities": x["n"], "lines_open": x["open"], "lines_closed": x["n"] - x["open"], "critical_open": x["crit"],
            "held_v4w": float(c.v4w or 0), "held_v4m": float(c.v4m or 0), "released_v4w": float(x["rw"] or 0), "released_v4m": float(x["rm"] or 0)}


def closure_of(t):
    r = t.closure_requests.select_related("decided_by", "requested_by").order_by("-requested_at", "-id").first()
    if not r:
        return None
    return {"id": r.id, "status": r.status, "decision": r.decision, "decision_label": r.get_decision_display() if r.decision else "",
            "decision_note": r.decision_note, "requested_at": r.requested_at, "requested_by": r.requested_by.full_name if r.requested_by_id else "",
            "decided_by": r.decided_by.full_name if r.decided_by_id else "", "decided_at": r.decided_at}


def sub_dict(s, user=None, role=None):
    t0 = today()
    return {"id": s.id, "number": s.number, "seq": s.seq, "title": s.title, "description": s.description, "assignee": s.assignee_id,
            "assignee_name": s.assignee.full_name if s.assignee_id else "", "start_date": s.start_date, "due_date": s.due_date, "weight": s.weight,
            "progress": s.progress, "status": s.status, "status_label": s.get_status_display(), "completed_date": s.completed_date,
            "completed_by": s.completed_by.full_name if s.completed_by_id else "", "completion_note": s.completion_note,
            "overdue": s.is_open and s.due_date is not None and s.due_date < t0, "days_left": (s.due_date - t0).days if s.due_date and s.is_open else None,
            "can_update": bool(user) and can_update_sub(s, user, role)}


def task_dict(t, user=None, role=None, full=False):
    t0 = today()
    c = t.constraint
    pend = c.requests.filter(status="pending", kind="tasks").exists() if c.is_open else False
    d = {"id": t.id, "number": t.number, "title": t.title, "description": t.description, "department": t.department, "priority": t.priority,
         "assignee": t.assignee_id, "assignee_name": t.assignee.full_name if t.assignee_id else "", "start_date": t.start_date, "due_date": t.due_date,
         "progress": t.progress, "status": t.status, "status_label": t.get_status_display(), "completed_date": t.completed_date,
         "completed_by": t.completed_by.full_name if t.completed_by_id else "", "completion_note": t.completion_note,
         "overdue": t.is_open and t.due_date is not None and t.due_date < t0, "days_left": (t.due_date - t0).days if t.due_date and t.is_open else None,
         "n_subtasks": t.subtasks.exclude(status="cancelled").count(),
         "constraint": {"id": c.id, "number": c.number, "title": c.title, "status": c.status, "owner_party": c.owner_party, "required_by": c.required_by,
                        "actual_date": c.actual_date, "control": c.control, "closure_pending": pend,
                        "held_v4m": float(c.v4m or 0), "held_v4w": float(c.v4w or 0)},
         "awaiting_pcm": t.status == "completed" and pend,
         "project_id": t.project_id, "project": t.project.code, "created_at": t.created_at, "updated_at": t.updated_at}
    if full:
        subs = list(t.subtasks.select_related("assignee", "completed_by", "task"))
        d["subtasks"] = [sub_dict(s, user, role) for s in subs]
        d["updates"] = [{"at": u.at, "user": u.user.full_name if u.user_id else "IPCM", "action": u.action, "note": u.note, "progress_from": u.progress_from,
                         "progress_to": u.progress_to, "changes": u.changes} for u in t.updates.select_related("user")[:300]]
        d["can_manage"] = bool(user) and can_manage(t, user, role)
        d["can_update"] = bool(user) and can_update(t, user, role)
        d["can_split"] = bool(user) and can_split(t, user, role)
        act = [s for s in subs if s.status != "cancelled"]
        d["has_subtasks"] = bool(act)
        d["subtasks_open"] = sum(1 for s in act if s.is_open)
        d["subtasks_done_on"] = max((s.completed_date for s in act if s.completed_date), default=None)
        d["created_by"] = t.created_by.full_name if t.created_by_id else ""
        d["facts"] = constraint_facts(c)
        d["closure"] = closure_of(t)
        d["is_last_open"] = t.is_open and not c.tasks.exclude(pk=t.pk).filter(status__in=OPEN).exists()
        d["siblings"] = [{"id": x.id, "number": x.number, "title": x.title, "status": x.status, "progress": x.progress}
                         for x in c.tasks.exclude(pk=t.pk).exclude(status="cancelled")]
    return d


def stats(qs):
    t0 = today()
    out = qs.aggregate(total=Count("id"), open=Count("id", filter=Q(status="open")), in_progress=Count("id", filter=Q(status="in_progress")),
                       completed=Count("id", filter=Q(status="completed")), cancelled=Count("id", filter=Q(status="cancelled")),
                       overdue=Count("id", filter=Q(status__in=OPEN, due_date__lt=t0)),
                       unassigned=Count("id", filter=Q(status__in=OPEN, assignee__isnull=True)))
    out["awaiting"] = qs.filter(status="completed", constraint__status="open",
                                constraint__in=ConstraintRequest.objects.filter(status="pending", kind="tasks").values("constraint")).count()
    return out
