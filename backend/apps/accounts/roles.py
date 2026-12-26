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
    ("draft_readiness", "Readiness", "Enter readiness as drafts and submit them for approval", "project"),
    ("approve_readiness", "Readiness", "Approve or return readiness changes", "project"),
    ("update_readiness", "Readiness", "Change readiness and imported values directly (with a reason)", "project"),
    ("confirm_no_issue", "Readiness", "Confirm No Issue activities", "project"),
    ("edit_version_note", "Readiness", "Edit plan-version notes", "project"),
    ("submit_cases", "Acceptance", "Submit uncontrolled works for acceptance and answer cost-reduction requests", "project"),
    ("decide_case_vp", "Acceptance", "Decide acceptance cases — step 1 (VP)", "global"),
    ("decide_case_ceo", "Acceptance", "Decide acceptance cases — step 2 (CEO)", "global"),
    ("decide_case_board", "Acceptance", "Decide acceptance cases — final (Board)", "global"),
    ("edit_constraints", "Constraints", "Raise and update constraints, link activities, comment", "project"),
    ("manage_constraints", "Constraints", "Assign owner, dates and priority; escalate, close, reopen and synchronise constraints; CPM logic", "project"),
    ("add_lookup_values", "Constraints", "Add dropdown values from forms (when allowed in System settings)", "project"),
    ("see_all_projects", "Organisation", "See every project (read-only unless another permission allows a change)", "global"),
    ("view_audit", "Organisation", "See the audit trail (project roles: of their projects)", "any"),
    ("administer", "Organisation", "Administer IPCM: projects, users, teams, roles, lookups and settings", "global"),
]
PERM_CODES = [p[0] for p in PERMISSIONS]
PERM_LABEL = {p[0]: p[2] for p in PERMISSIONS}
ESCALATION = {1: "approve_readiness", 2: "decide_case_vp", 3: "decide_case_ceo"}   # who receives an escalated constraint, by level
STEP_PERM = {"vp": "decide_case_vp", "ceo": "decide_case_ceo", "board": "decide_case_board"}
STEP_ROLE = {"vp": "VP", "ceo": "CEO", "board": "BOARD"}     # built-in role named in step labels ("Awaiting VP of Project Management")

# Built-in roles: separation of duties — the PCM prepares, the PD approves, executives decide acceptance, administrators administer.
BUILTIN = [
    # code, name, scope, description, permissions
    ("PD", "Project Director", "project", "Approves readiness, controls the master schedule and submits uncontrolled works (one per project).",
     ["import_lookahead", "import_master", "lock_imports", "approve_readiness", "update_readiness", "confirm_no_issue", "edit_version_note",
      "submit_cases", "edit_constraints", "manage_constraints", "add_lookup_values", "view_audit"]),
    ("PCM", "PCM — Project Controls", "project", "Imports the look-aheads, prepares readiness and submits it to the PD; manages constraints.",
     ["import_lookahead", "import_master", "draft_readiness", "confirm_no_issue", "edit_version_note", "edit_constraints", "manage_constraints", "add_lookup_values",
      "view_audit"]),
    ("PLAN", "Planner / Scheduler", "project", "Supports the PCM: imports the look-aheads and drafts readiness for approval.",
     ["import_lookahead", "draft_readiness", "edit_version_note", "edit_constraints"]),
    ("SITE", "Site / Construction engineer", "project", "Raises and updates site constraints and links the affected activities.",
     ["edit_constraints"]),
    ("ENG", "Engineering coordinator", "project", "Raises and updates design and drawing constraints.", ["edit_constraints"]),
    ("PROC", "Procurement officer", "project", "Raises and updates procurement and material constraints.", ["edit_constraints"]),
    ("VIEW", "Project viewer", "project", "Reads the project's data and downloads reports.", []),
    ("VP", "VP of Project Management", "global", "Sees every project; first decision on acceptance cases; level-2 escalations.",
     ["see_all_projects", "decide_case_vp", "view_audit"]),
    ("CEO", "CEO — Infrastructure BU", "global", "Sees every project; second decision on acceptance cases; level-3 escalations.",
     ["see_all_projects", "decide_case_ceo", "view_audit"]),
    ("BOARD", "Board of Directors", "global", "Sees every project; final decision on acceptance cases.", ["see_all_projects", "decide_case_board", "view_audit"]),
    ("HQ", "HQ viewer", "global", "Sees every project, read-only.", ["see_all_projects", "view_audit"]),
    ("AUDIT", "Auditor (read-only)", "global", "Sees every project and the audit trail, read-only — for internal audit and ISO 27001 reviews.",
     ["see_all_projects", "view_audit"]),
    ("ADMIN", "System administrator", "global", "Administers IPCM. Does not approve project data unless also on the project team.",
     ["see_all_projects", "view_audit", "administer"]),
]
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
                     "permissions": frozenset(p for p in (r.permissions or []) if p in PERM_CODES), "email_notify": r.email_notify, "sort": r.sort}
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
