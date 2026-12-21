"""Who may do what. One place for every permission rule (mirrors the Roles & permissions matrix)."""
from rest_framework.exceptions import NotFound, PermissionDenied

from apps.accounts.models import ProjectMembership

from .models import Project

PROJECT_ROLES = ["PD", "PCM", "ENG", "PROC", "VIEW"]
GLOBAL_ROLES = ["VP", "CEO", "BOARD", "HQ", "ADMIN"]
ROLE_LABELS = {"PD": "Project Director", "PCM": "PCM — Project Controls", "ENG": "Engineering coordinator",
               "PROC": "Procurement officer", "VIEW": "Project viewer", "VP": "VP of Project Management",
               "CEO": "CEO — Infrastructure BU", "BOARD": "Board of Directors", "HQ": "HQ viewer", "ADMIN": "System administrator"}


def role_on(user, project):
    if not user or not user.is_authenticated or not user.is_active:
        return None
    m = ProjectMembership.objects.filter(user=user, project=project).values_list("role", flat=True).first()
    if m:
        return m
    if user.is_superuser:
        return "ADMIN"
    return user.global_role if user.global_role in GLOBAL_ROLES else None


def accessible_projects(user):
    qs = Project.objects.filter(is_active=True)
    if user.sees_all_projects:
        return qs
    return qs.filter(memberships__user=user).distinct()


def scoped_projects(request):
    """Projects the user can see, narrowed to the project chosen in the sidebar (?project=<code>); “ALL” or none = all of them."""
    qs = accessible_projects(request.user)
    code = (request.query_params.get("project") or "").strip()
    return qs.filter(code=code) if code and code.upper() != "ALL" else qs


class Portfolio:
    """Read-only pseudo project: every project the user can see ("All projects" in the sidebar).
    Supports the read paths used by lists, summaries, dashboards and reports; all writes are refused
    because the role is "ALL", which no rule grants anything."""
    is_portfolio = True
    pk = id = 0
    code = "ALL"
    name = "All projects"
    import_locked = False
    locked_by = None
    locked_at = None

    def __init__(self, projects):
        projects = list(projects)
        self.ids = [p.id for p in projects]
        self.codes = {p.id: p.code for p in projects}
        weeks = sorted(p.first_week for p in projects if p.first_week)
        self.first_week = weeks[0] if weeks else None
        self.views = {p.id: p.schedule_view for p in projects}
        vs = set(self.views.values())
        self.schedule_view = vs.pop() if len(vs) == 1 else "mixed"
        files = [p.lookahead_file for p in projects if p.lookahead_file]
        self.lookahead_file = f"{len(files)} project file{'s' if len(files) != 1 else ''}" if files else ""

    def _qs(self, label):
        from django.apps import apps
        return apps.get_model(label).objects.filter(project_id__in=self.ids)

    @property
    def activities(self):
        return self._qs("lookahead.Activity").filter(sched_q(self))

    @property
    def cases(self):
        return self._qs("lookahead.AcceptanceCase").filter(sched_q(self))

    @property
    def constraints(self):
        return self._qs("controls.Constraint").filter(constraint_q(self))

    @property
    def plan_versions(self):
        return self._qs("lookahead.PlanVersion").filter(sched_q(self))

    @property
    def imports(self):
        return self._qs("core.ImportBatch")


def is_portfolio(project):
    return getattr(project, "is_portfolio", False)


def scope(project, prefix="project"):
    """Filter kwargs selecting rows of one project or of the whole portfolio."""
    return {f"{prefix}_id__in": project.ids} if is_portfolio(project) else {prefix: project}


# --- Internal (Al-Ayuni) / External (client) schedules ---------------------
def _views(v):
    return ["int", "ext"] if v in ("both", "mixed", None, "") else [v]


def shown_schedules(project):
    """Schedules a project shows, from its “Schedules shown” setting."""
    if is_portfolio(project):
        return sorted({s for v in project.views.values() for s in _views(v)})
    return _views(project.schedule_view)


def sched_q(project, prefix="", blank=False):
    """Q selecting the rows of the schedules the project shows (each project's own setting in the portfolio).
    blank=True also keeps rows without a schedule (constraints from the logs or raised by hand)."""
    from django.db.models import Q
    extra = [""] if blank else []
    if is_portfolio(project):
        q = Q(pk__in=[])
        for pid, v in project.views.items():
            q |= Q(**{f"{prefix}project_id": pid, f"{prefix}schedule__in": _views(v) + extra})
        return q
    return Q(**{f"{prefix}schedule__in": _views(project.schedule_view) + extra})


def constraint_q(project, prefix=""):
    """Q selecting the constraints a project shows: those of its schedules, plus manual ones without a schedule."""
    return sched_q(project, prefix, blank=True)


def shown(project, model):
    """Visible rows of a model with a schedule field (Activity, PlanVersion, AcceptanceCase, Constraint)."""
    from django.apps import apps
    m = apps.get_model(model) if isinstance(model, str) else model
    if m._meta.label == "controls.Constraint":
        return m.objects.filter(**scope(project)).filter(constraint_q(project))
    return m.objects.filter(**scope(project)).filter(sched_q(project))


def project_and_role(request, project_id):
    if str(project_id) == "0":
        return Portfolio(accessible_projects(request.user)), "ALL"
    try:
        project = Project.objects.get(pk=project_id)
    except Project.DoesNotExist:
        raise NotFound("Project not found")
    role = role_on(request.user, project)
    if not role:
        raise PermissionDenied("You are not on this project's team.")
    return project, role


def require(condition, message="Your role does not allow this action."):
    if not condition:
        raise PermissionDenied(message)


def require_admin(user):
    require(user.is_admin, "Only a system administrator can do this.")


# --- rule set -------------------------------------------------------------
def can_import_lookahead(role, project):
    """Master schedule: the PD, or the PCM while the import is unlocked. Weekly / monthly look-aheads: PD or PCM."""
    return role == "PD" or (role == "PCM" and not project.import_locked)


def can_import_plan(role, project, kind, schedule="int"):
    """The master lock applies to a schedule that already has a master schedule (the first one of a schedule is always allowed)."""
    if kind != "ms":
        return role in ("PD", "PCM")
    first = not project.plan_versions.filter(kind="ms", schedule=schedule).exists()
    return role == "PD" or (role == "PCM" and (first or not project.import_locked))


def can_add_lookup_value(user, role):
    from .models import SystemSetting
    return user.is_admin or (SystemSetting.get().allow_team_add_values and role in ("PD", "PCM"))


STEP_ROLE = {"vp": "VP", "ceo": "CEO", "board": "BOARD"}

PERMISSION_MATRIX = [
    ["See the project's data", {"PD": True, "PCM": True, "ENG": True, "PROC": True, "VIEW": True, "VP": "All", "CEO": "All", "BOARD": "All", "HQ": "All", "ADMIN": "All"}],
    ["Import look-ahead", {"PD": "Any time", "PCM": "Until locked"}],
    ["Change imported values (budget, 4W/3M/4M, dates)", {"PD": "With reason"}],
    ["Enter readiness as drafts and submit", {"PCM": True}],
    ["Approve or return readiness", {"PD": True}],
    ["Update readiness directly", {"PD": "With reason"}],
    ["Submit uncontrolled works for acceptance", {"PD": True}],
    ["Accept or require cost reduction", {"VP": "Step 1", "CEO": "Step 2", "BOARD": "Final"}],
    ["Answer cost-reduction requests", {"PD": True}],
    ["Raise and update constraints", {"PD": True, "PCM": True, "ENG": True, "PROC": True}],
    ["Assign owner, required date and priority; escalate", {"PD": True, "PCM": True}],
    ["Link activities to a constraint", {"PD": True, "PCM": True, "ENG": True, "PROC": True}],
    ["Close and reopen constraints (with evidence)", {"PD": True, "PCM": True}],
    ["Add, change or remove activity relationships (CPM logic)", {"PD": True, "PCM": True}],
    ["Add dropdown values from forms", {"PD": "If allowed", "PCM": "If allowed", "ADMIN": True}],
    ["Download standard reports", {"PD": True, "PCM": True, "ENG": True, "PROC": True, "VIEW": True, "VP": True, "CEO": True, "BOARD": True, "HQ": True, "ADMIN": True}],
    ["Manage projects, users, teams, lookups and settings", {"ADMIN": True}],
]
