from django.db import transaction

from apps.accounts.models import ProjectMembership, User

from .models import AuditLog, LookupList, LookupValue, Notification


def _digest(prev, e):
    import hashlib
    import json
    body = json.dumps([prev, e.created_at.isoformat(), e.project_code, e.user_name, e.role, e.entity, e.entity_id, e.action,
                       e.changes, e.note, e.ip or ""], sort_keys=True, default=str, ensure_ascii=False)
    return hashlib.sha256(body.encode()).hexdigest()


def audit(project, user, role, entity, entity_id, action, changes=None, note=""):
    """Append one entry to the audit trail (with the request's IP / browser and a hash chained to the previous entry)."""
    from django.db import transaction
    from django.utils import timezone

    from .middleware import current_request_meta
    ip, ua = current_request_meta()
    u = user if user and getattr(user, "is_authenticated", False) else None
    pr = project if project is not None and getattr(project, "pk", None) and not getattr(project, "is_portfolio", False) else None
    with transaction.atomic():
        last = AuditLog.objects.select_for_update().order_by("-id").only("hash").first()
        e = AuditLog(project=pr, project_code=getattr(pr, "code", "") or "", user=u, user_name=(u.full_name or u.email) if u else "System",
                     role=role or "", entity=entity, entity_id=str(entity_id)[:40], action=str(action)[:80], changes=changes or [],
                     note=note or "", ip=ip, user_agent=ua, created_at=timezone.now())
        e.prev_hash = last.hash if last else ""
        e.hash = _digest(e.prev_hash, e)   # sealed before it is written: one insert
        e.save()
    return e


def verify_chain(limit=None):
    """Recompute the hash chain. Returns {"checked", "ok", "first_bad"}. Entries written before v5.0 have no hash and are skipped."""
    qs = AuditLog.objects.order_by("id").exclude(hash="")
    checked, prev, bad = 0, None, None
    for e in qs.iterator(chunk_size=2000):
        if prev is not None and e.prev_hash != prev:
            bad = bad or {"id": e.id, "at": e.created_at, "reason": "the entry before it was changed or deleted"}
        if _digest(e.prev_hash, e) != e.hash:
            bad = bad or {"id": e.id, "at": e.created_at, "reason": "the entry itself was changed"}
        prev, checked = e.hash, checked + 1
        if limit and checked >= limit:
            break
    return {"checked": checked, "ok": bad is None, "first_bad": bad}


def history(entity, entity_id, limit=100):
    return [{"at": h.created_at, "user": h.user.full_name if h.user else (h.user_name or "System"), "role": h.role, "action": h.action,
             "changes": h.changes, "note": h.note}
            for h in AuditLog.objects.filter(entity=entity, entity_id=str(entity_id)).select_related("user")[:limit]]


def notify(users, title, body="", level="info", project=None, link="", cc=False, email=True):
    """In-app notifications (the header bell). cc=True: for information and follow-up. email=False: in-app only (6.14 workflow
    notifications — e-mail copies are not sent for them)."""
    seen = set()
    rows = []
    for u in users:
        if u and u.pk not in seen and u.is_active:
            seen.add(u.pk)
            rows.append(Notification(user=u, project=project, title=title[:200], body=body[:500], level=level, link=link[:200], cc=cc))
    Notification.objects.bulk_create(rows)
    if email:
        from . import mailer         # e-mail copies, when System settings → E-mail notifications is on
        mailer.queue(rows)
    return len(rows)


def tell(to, cc, title, body="", level="info", project=None, link="", actor=None):
    """Workflow notification (the Roles & Responsibilities matrix): To = expected to act, CC = for information and follow-up.
    Someone in both gets To only; the person who acted is not notified of their own action. Each row records the e-mail it
    stands for: sent when System settings → E-mail notifications is on, otherwise kept as a simulated e-mail."""
    skip = {actor.pk} if actor is not None and getattr(actor, "pk", None) else set()
    to = [u for u in {u.pk: u for u in to if u}.values() if u.pk not in skip]
    ids = {u.pk for u in to} | skip
    cc = [u for u in {u.pk: u for u in cc if u}.values() if u.pk not in ids]
    return notify(to, title, body, level, project, link) + notify(cc, title, body, level, project, link, cc=True)


def department_team(project, department):
    """Project members who work for this department (roles that are given a department per project, e.g. Site Department)."""
    from apps.accounts import roles as R
    if not department:
        return User.objects.none()
    return User.objects.filter(memberships__project=project, memberships__role__in=R.department_codes("member"),
                               memberships__department=department, is_active=True).distinct()


def head_office(department, heads=False):
    """Head office people who follow this department across projects: Focal Points (heads=False) or Heads of Department
    (heads=True — the roles that may escalate overdue constraints)."""
    from apps.accounts import roles as R
    if not department:
        return User.objects.none()
    codes = [c for c in R.department_codes("head_office") if R.has(c, "escalate_overdue") == heads]
    return User.objects.filter(global_role__in=codes, department=department, is_active=True)


def team(project, *roles):
    return User.objects.filter(memberships__project=project, memberships__role__in=roles, is_active=True)


def global_users(*roles):
    return User.objects.filter(global_role__in=roles, is_active=True)


def team_with(project, *perms):
    """Active members of the project whose role grants any of these permissions (recipients by duty, not by role name)."""
    from apps.accounts import roles as R
    codes = {c for p in perms for c in R.with_perm(p, "project")}
    return User.objects.filter(memberships__project=project, memberships__role__in=codes, is_active=True).distinct()


def global_with(*perms):
    """Active people whose global role grants any of these permissions."""
    from apps.accounts import roles as R
    codes = {c for p in perms for c in R.with_perm(p, "global")}
    return User.objects.filter(global_role__in=codes, is_active=True)


def ensure_lookup_values(key, values, user=None, project=None):
    """Add unseen values (from imports or forms) to a shared list. Returns how many were added."""
    try:
        lst = LookupList.objects.get(key=key)
    except LookupList.DoesNotExist:
        return 0
    existing = set(lst.values.values_list("value", flat=True))
    start = lst.values.count()
    new = []
    for v in values:
        v = (v or "").strip() if isinstance(v, str) else v
        if v and isinstance(v, str) and v not in existing:
            existing.add(v)
            new.append(LookupValue(list=lst, value=v[:200], sort_order=start + len(new), created_by=user, added_on_project=project))
    with transaction.atomic():
        LookupValue.objects.bulk_create(new, ignore_conflicts=True)
    return len(new)


def memberships_for(project):
    return ProjectMembership.objects.filter(project=project).select_related("user")
