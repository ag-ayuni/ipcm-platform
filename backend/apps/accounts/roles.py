"""Role-based access control (RBAC).

A **role** is a named set of **permissions**. Code never asks "is this person a PD?" but "may this role approve readiness?",
so an administrator can add roles (System administration → Roles & permissions) and give them exactly the permissions needed.

* Project roles are given per project (Project teams); global roles apply to every project the person sees.
* Built-in roles carry the workflow defaults below; their permissions are fixed so the approval chain always works.
  Custom roles are created, changed and switched off by administrators.
* Lookups go through a small per-process cache (refreshed when roles change, and at most every CACHE_SECONDS).
"""
import threading
import time

# (code, group, label, scope) — scope "project": acts on a project's data; "global": organisation-wide
PERMISSIONS = [
    ("import_lookahead", "Look-ahead", "Import the 4-week and 4-month look-ahead", "project"),
    ("import_master", "Look-ahead", "Import the master schedule while imports are unlocked", "project"),
    ("lock_imports", "Look-ahead", "Control the master schedule: import any time, lock / unlock imports, set the baseline", "project"),
    ("request_confirmation", "Look-ahead", "Send look-ahead confirmation requests to the PD and PM", "project"),
    ("confirm_lookahead", "Look-ahead", "Confirm the look-ahead (within one day of the request)", "project"),
    ("draft_readiness", "Readiness", "Enter readiness as drafts and submit them for approval", "project"),
    ("approve_readiness", "Readiness", "Approve or return readiness changes", "project"),
    ("update_readiness", "Readiness", "Change readiness and imported values directly (with a reason)", "project"),
    ("confirm_no_issue", "Readiness", "Classify No Issue activities as Confirmed or Not Confirmed (within one day)", "project"),
    ("review_no_issue", "Readiness", "Review Not Confirmed activities: return for confirmation or classify as a constraint", "project"),
    ("edit_version_note", "Readiness", "Edit plan-version notes", "project"),
    ("submit_cases", "Acceptance", "Submit uncontrolled works for acceptance and answer cost-reduction requests", "project"),
    ("decide_case_vp", "Acceptance", "Decide acceptance cases — step 1 (VP)", "global"),
    ("decide_case_ceo", "Acceptance", "Decide acceptance cases — step 2 (CEO)", "global"),
    ("decide_case_board", "Acceptance", "Decide acceptance cases — final (Board)", "global"),
    ("edit_constraints", "Constraints", "Raise and update constraints, link activities, comment", "project"),
    ("manage_constraints", "Constraints", "Approve, reject, reassign and escalate constraints; decide closure (completed tasks) and Not Our Responsibility requests", "project"),
    ("request_closure", "Constraints", "Submit closure and Not Our Responsibility requests for the department's constraints", "project"),
    ("escalate_overdue", "Constraints", "Escalate overdue constraints of the department manually", "any"),
    ("add_lookup_values", "Constraints", "Add dropdown values from forms (when allowed in System settings)", "project"),
    ("manage_tasks", "Tasks", "Create tasks and subtasks for the department's own constraints, assign, change dates, cancel", "project"),
    ("update_tasks", "Tasks", "Update the progress of the department's tasks (assignees always update their own)", "project"),
    ("see_all_projects", "Organisation", "See every project (read-only unless another permission allows a change)", "global"),
    ("follow_up_department", "Organisation", "Follow up the constraints of the assigned department across projects (sees that department only)", "global"),
    ("view_audit", "Organisation", "See the audit trail (project roles: of their projects)", "any"),
    ("administer", "Organisation", "Administer IPCM: projects, users, teams, roles, lookups and settings", "global"),
]
PERM_CODES = [p[0] for p in PERMISSIONS]
PERM_LABEL = {p[0]: p[2] for p in PERMISSIONS}
ESCALATION = {1: "approve_readiness", 2: "decide_case_vp", 3: "decide_case_ceo"}   # who receives an escalated constraint, by level
STEP_PERM = {"vp": "decide_case_vp", "ceo": "decide_case_ceo", "board": "decide_case_board"}
STEP_ROLE = {"vp": "VP", "ceo": "CEO", "board": "BOARD"}     # built-in role named in step labels ("Awaiting VP of Project Management")

# Site departments (the Responsible department list): a Site Department member, Head Office Focal Point and Head of Department
# each work for one of them.
DEPARTMENTS = ["Technical", "Procurement", "Construction Management", "Project Management", "Interface", "Commercial", "Quality", "HSE", "Finance"]
DEPARTMENT_ROLES = ("SITE", "FOCAL", "HOD")
DEFAULT_DEPARTMENT_SCOPE = {"SITE": "member", "FOCAL": "head_office", "HOD": "head_office"}

_PCM = ["import_lookahead", "import_master", "request_confirmation", "draft_readiness", "review_no_issue", "edit_version_note", "edit_constraints",
        "manage_constraints", "add_lookup_values", "view_audit"]

# Built-in roles — the Roles & Responsibilities matrix of Al-Ayuni (6.14). Separation of duties: the PCM administers the project's
# constraints, the PD confirms, the PM classifies No Issue work, departments clear their constraints, Head Office follows up.
BUILTIN = [
    # code, name, scope, description, permissions
    ("PCM", "Project Controls Manager (PCM) — Project Admin", "project",
     "Sends look-ahead confirmation requests to the PD and PM; exclusive authority to approve, reject or reassign constraints; closes them by confirming "
     "or returning the closure requests of completed tasks; decides Not Our Responsibility requests; manages escalations; exports project data.", _PCM),
    ("PD", "Project Director (PD)", "project",
     "Reviews and confirms the look-ahead within one day of the request; approves readiness; reviews Not Confirmed activities (one per project).",
     ["import_lookahead", "import_master", "lock_imports", "confirm_lookahead", "approve_readiness", "update_readiness", "review_no_issue", "edit_version_note",
      "submit_cases", "edit_constraints", "add_lookup_values", "view_audit"]),
    ("PM", "Project Manager (PM)", "project", "Classifies the reported No Issue activities as Confirmed or Not Confirmed within one day.", ["confirm_no_issue"]),
    ("SITE", "Site Department", "project",
     "Technical, Procurement, Construction Management, Interface, Commercial, Quality, HSE or Finance: submits closure requests for its constraints and "
     "Not Our Responsibility requests within three days; creates, assigns and updates the tasks and subtasks of its constraints.",
     ["edit_constraints", "request_closure", "manage_tasks", "update_tasks"]),
    ("PLAN", "Planner", "project", "Read-only access to the project's information and records.", []),
    ("SUPER", "Super Admin (Head Office Management)", "global",
     "All projects: uploads and manages look-ahead data, has every PCM permission on every project, monitors performance and dashboards.",
     ["see_all_projects", "lock_imports", *_PCM]),
    ("FOCAL", "Head Office Focal Point", "global",
     "Designated by the Head of Department: follows up the site department on its constraints until they are closed.", ["see_all_projects", "follow_up_department"]),
    ("HOD", "Head of Department (Head Office)", "global",
     "Monitors the department's overdue constraints, follows up the site teams and escalates overdue constraints manually.",
     ["see_all_projects", "follow_up_department", "escalate_overdue"]),
    ("VP", "VP of Project Management", "global", "Sees every project; first decision on acceptance cases; level-2 escalations.",
     ["see_all_projects", "decide_case_vp", "view_audit"]),
    ("CEO", "CEO — Infrastructure BU", "global", "Sees every project; second decision on acceptance cases; level-3 escalations.",
     ["see_all_projects", "decide_case_ceo", "view_audit"]),
    ("BOARD", "Board of Directors", "global", "Sees every project; final decision on acceptance cases.", ["see_all_projects", "decide_case_board", "view_audit"]),
    ("ADMIN", "System administrator", "global", "Administers IPCM. Does not approve project data unless also on the project team.",
     ["see_all_projects", "view_audit", "administer"]),
]
# Notifications each built-in role receives (in the app; the same as e-mail once it is switched on) — To: expected to act; CC: for information.
NOTIFICATIONS = {
    "SUPER": "Revenue release (CC) · escalations (CC) · requests when a project has no PCM (To)",
    "PCM": "Closure requests, also when a constraint's tasks are completed (To) · Not Our Responsibility requests (To) · Not Confirmed activities (To) · tasks assigned / overdue (CC) · revenue release (CC) · escalations (CC)",
    "PD": "Look-ahead confirmation requests (To) · Not Confirmed activities (To) · requests and decisions (CC) · revenue release (To) · readiness to approve (To)",
    "PM": "No Issue confirmation requests (To) · returned for confirmation (To) · revenue release (To)",
    "SITE": "Constraints assigned to the department (To) · decisions on its requests (To) · reminders 7 days and 1 day before (To) · tasks and subtasks assigned, due and overdue (To) · closure confirmed or returned (To)",
    "FOCAL": "Final 1-day reminders (To) · overdue escalations (CC) · constraints assigned to the department (CC)",
    "HOD": "Overdue escalation one day after the required date (To)",
    "PLAN": "None",
    "VP": "Acceptance cases at step 1 (To) · level-2 escalations (To)",
    "CEO": "Acceptance cases at step 2 (To) · level-3 escalations (To)",
    "BOARD": "Acceptance cases for final decision (To)",
    "ADMIN": "None",
}

# 6.13 roles replaced by the 6.14 matrix → the role their holders move to (and the department a Site Department member gets)
RETIRED = {"ENG": ("SITE", "Technical"), "PROC": ("SITE", "Procurement"), "VIEW": ("PLAN", ""), "HQ": ("PLAN", ""), "AUDIT": ("PLAN", "")}
BUILTIN_CODES = [b[0] for b in BUILTIN]

CACHE_SECONDS = 30
_lock = threading.Lock()
_cache = {"at": 0.0, "roles": None}


def invalidate():
    with _lock:
        _cache["at"], _cache["roles"] = 0.0, None


def _load():
    from .models import Role
    return {r.code: {"code": r.code, "name": r.name, "scope": r.scope, "description": r.description, "is_system": r.is_system, "is_active": r.is_active,
                     "permissions": frozenset(p for p in (r.permissions or []) if p in PERM_CODES), "email_notify": r.email_notify, "sort": r.sort,
                     "department_scope": r.department_scope}
            for r in Role.objects.all()}


def all_roles():
    """{code: role dict} — every role, active or not."""
    now = time.monotonic()
    with _lock:
        from django.conf import settings
        if _cache["roles"] is not None and now - _cache["at"] < getattr(settings, "IPCM_CACHE_SECONDS", CACHE_SECONDS):
            return _cache["roles"]
    roles = _load()
    if not roles:                       # before the data migration ran (fresh database, tests): the built-in defaults
        roles = {c: {"code": c, "name": n, "scope": s, "description": d, "is_system": True, "is_active": True, "permissions": frozenset(p),
                     "department_scope": DEFAULT_DEPARTMENT_SCOPE.get(c, ""),
                     "email_notify": True, "sort": i} for i, (c, n, s, d, p) in enumerate(BUILTIN)}
    with _lock:
        _cache["roles"], _cache["at"] = roles, now
    return roles


def get(code):
    return all_roles().get(code or "")


def perms(code):
    r = get(code)
    return r["permissions"] if r and r["is_active"] else frozenset()


def has(code, perm):
    return perm in perms(code)


def label(code):
    r = get(code)
    return r["name"] if r else (code or "")


def codes(scope=None, active_only=True):
    rs = sorted(all_roles().values(), key=lambda r: (r["sort"], r["name"]))
    return [r["code"] for r in rs if (scope is None or r["scope"] == scope) and (r["is_active"] or not active_only)]


def with_perm(perm, scope=None):
    return [c for c in codes(scope) if has(c, perm)]


def department_scope(code):
    """'' · 'member' (a department per project membership) · 'head_office' (one department across projects)."""
    return (get(code) or {}).get("department_scope", "")


def department_codes(kind=None):
    return [c for c in codes() if department_scope(c) and (kind is None or department_scope(c) == kind)]


def defaults_of(code):
    """Built-in defaults (name, scope, description, permissions, department scope) or None for a custom role."""
    for c, name, scope, desc, perms in BUILTIN:
        if c == code:
            return {"name": name, "scope": scope, "description": desc[:300], "permissions": list(perms), "department_scope": DEFAULT_DEPARTMENT_SCOPE.get(c, "")}
    return None


def uncovered():
    """Permissions no active role holds — the workflow step they allow cannot happen."""
    held = set()
    for r in all_roles().values():
        if r["is_active"]:
            held |= set(r["permissions"])
    return [p for p in PERM_CODES if p not in held]


class _Labels:
    """Drop-in for the former ROLE_LABELS dict: ROLE_LABELS[code] / .get(code)."""
    def __getitem__(self, code):
        return label(code)

    def get(self, code, default=""):
        r = get(code)
        return r["name"] if r else default


ROLE_LABELS = _Labels()


def matrix():
    """Permissions × active roles, for the Roles & permissions matrix and the user guide."""
    return [[label_, {c: True for c in codes() if has(c, code)}] for code, _, label_, _ in PERMISSIONS]
