"""Initial set-up: reference data, lookups, settings, one account per role and the first project — Diriyah Gate Phase II
Infrastructure Package 1 (DGI) — loaded from its 4-month look-ahead (backend/initial_data/), through the normal importer and
its checks. Further files are imported in the application (Data import).

--data PATH (or IPCM_INITIAL_DATA=PATH) points at another folder. A project is loaded from the files of it that are present;
the Imam Muslim Road files (IMR) are recognised too and used by the automated tests. Idempotent: reference data is always
refreshed; projects, accounts and file imports run only when missing. Use --reset to wipe projects and role accounts first.
"""
import json
import re
import os
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import ProjectMembership, User
from apps.core.excel import to_date, to_dec
from apps.core.lookups import DEFINITIONS, ensure_definitions
from apps.core.models import ImportBatch, Notification, Project, SystemSetting
from apps.core.services import ensure_lookup_values
from apps.lookahead.models import Activity

INITIAL_DATA = Path(__file__).resolve().parents[4] / "initial_data"
# Projects and the files each is loaded from (kind → file name). The first project is always created; the others only when
# their files are in the data folder. Imports run master schedule first (baseline), then the month, then the week.
PROJECTS = [
    {"code": "DGI", "name": "Construction of Diriyah Gate Phase II Infrastructure Package 1",   # as named in the P6 export of the file
     "files": {"4m": "4_Months_Look_Ahead-DG_Infra.xlsx"}, "enforce": True},
    # named after their files (the files carry no project name) — rename them in Projects. Loaded as the files are: their
    # Controlled / Uncontrolled activities lack Remarks / Action Date (SSRR 236 of 236, GTE 882 of 1,224 without Remarks), so the
    # mandatory Remarks + Action Date check is not applied to this first load; they show under “Without remarks”.
    {"code": "SSRR", "name": "SSRR", "files": {"4m": "4_Months_Look_Ahead-SSRR.xlsx"}, "enforce": False},
    {"code": "GTE", "name": "GTE", "files": {"4m": "4_Months_Look_Ahead-GTE.xlsx"}, "enforce": False,
     "sheet": "4 Months Look Ahead - GTE"},      # the file's other look-ahead sheet holds another project's activities
    {"code": "IMR", "name": "Imam Muslim Road",
     "files": {"ms": "Imam_Muslim_Master_Schedule.xlsx", "4m": "4_Months_Look_Ahead.xlsx", "4w": "4_Weeks_Look_Ahead.xlsx"}, "enforce": False},
]
# One sign-in account per role so the workflows can be used; replace them with real people in Users & access.
# (role, title, department) — the Roles & Responsibilities matrix (6.14)
TEAM = [("PD", "Project Director", ""), ("PCM", "Project Controls Manager", ""), ("PM", "Project Manager", ""),
        ("SITE", "Engineering Coordinator", "Technical"), ("SITE", "Procurement Officer", "Procurement"),
        ("SITE", "Construction Manager", "Construction Management"), ("PLAN", "Planner", "")]
# 6.17.4 — one Site Department account for every other department, so each responsible party can create, work on and
# complete the tasks of its constraints. Titles for the built-in departments; a department added later gets "<name> Engineer".
DEPT_TITLES = {"Interface": "Interface Engineer", "Project Management": "Project Engineer", "HSE": "HSE Engineer", "Quality": "QA/QC Engineer",
               "Commercial": "Commercial Engineer", "Finance": "Finance Officer", "Logistics": "Logistics Officer"}
# (title, role, business unit, department)
GLOBAL = [("VP of Project Management", "VP", "HQ", ""), ("CEO — Infrastructure BU", "CEO", "Infrastructure BU", ""), ("Board Member", "BOARD", "HQ", ""),
          ("Head Office Management", "SUPER", "HQ", ""), ("Focal Point — Technical", "FOCAL", "HQ", "Technical"),
          ("Head of Technical Department", "HOD", "HQ", "Technical"), ("System Administrator", "ADMIN", "HQ", "")]


def slug(s):
    return re.sub(r"[^a-z0-9]+", ".", s.lower()).strip(".")


def department_title(dept):
    return DEPT_TITLES.get(dept) or f"{dept} Engineer"


class Command(BaseCommand):
    help = "Reference data, one account per role and the first project (DGI) with its 4-month look-ahead"

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete projects and non-superuser accounts first")
        parser.add_argument("--if-empty", action="store_true", help="Only load when no projects exist yet (safe on every start)")
        parser.add_argument("--add-missing", action="store_true",
                            help="With --if-empty: on an existing installation, add the initial projects that were never created "
                                 "(a project an administrator deleted is not added again)")
        parser.add_argument("--department-accounts", action="store_true",
                            help="Existing installation: add a Site Department account on each project for every department that has "
                                 "nobody there yet (then nothing else runs)")
        parser.add_argument("--data", default=os.getenv("IPCM_INITIAL_DATA") or os.getenv("UFUQ_INITIAL_DATA") or str(INITIAL_DATA),
                            help="Folder with the projects' Excel files (default: backend/initial_data)")

    @transaction.atomic
    def handle(self, *args, **opts):
        try:
            return self._handle(*args, **opts)
        finally:
            from apps.core.perf import bump     # data may have changed: cached read answers must be recomputed
            bump()

    def _handle(self, *args, **opts):
        from apps.core.excel import open_workbook

        from apps.lookahead.services import import_plan, parse_plan

        # no built-in default password (OWASP A07): use DEMO_PASSWORD, or a random one printed once
        pw = os.getenv("DEMO_PASSWORD") or ""
        generated = not pw
        if generated:
            import secrets
            pw = secrets.token_urlsafe(12)
        only = None
        if opts.get("department_accounts"):
            ensure_definitions()
            n = self._department_accounts([p for p in Project.objects.filter(is_active=True) if not getattr(p, "is_portfolio", False)], pw)
            self.stdout.write(f"Department accounts added: {n}")
            if generated and n:
                self.stdout.write(self.style.WARNING(f"DEMO_PASSWORD was not set — the new accounts use this one-time password: {pw}"))
            return
        if opts["if_empty"] and Project.objects.exists():
            ensure_definitions()
            if not opts.get("add_missing"):
                self.stdout.write("Projects already exist — initial load skipped (lookups refreshed).")
                return
            from apps.core.models import AuditLog
            deleted = {c for c in AuditLog.objects.filter(entity="project", action__endswith=" deleted").values_list("project_code", flat=True)}
            deleted |= {a.split(" ")[1] for a in AuditLog.objects.filter(entity="project", action__startswith="Project ", action__endswith=" deleted").values_list("action", flat=True)}
            folder = Path(opts["data"]) if opts.get("data") else None
            shipped = {x["code"] for x in PROJECTS if folder and all((folder / f).exists() for f in x["files"].values())}
            only = shipped - set(Project.objects.values_list("code", flat=True)) - deleted
            if not only:
                self.stdout.write("Projects already exist — initial load skipped (lookups refreshed).")
                return
        if opts["reset"]:
            Project.objects.all().delete()
            User.objects.filter(is_superuser=False).delete()
        ensure_definitions()
        SystemSetting.get()
        self.stdout.write(f"Lookup lists: {len(DEFINITIONS)}")

        data = Path(opts["data"]) if opts.get("data") else None

        def mk(email, full_name, title, bu, g="", dept=""):
            u, created = User.objects.get_or_create(email=email, defaults=dict(username=email, full_name=full_name, job_title=title, business_unit=bu, global_role=g,
                                                                               department=dept))
            if created:
                u.set_password(pw)
                u.save()
            return u

        projects = []
        for i, spec in enumerate(PROJECTS):
            present = {k: data / f for k, f in spec["files"].items() if data and (data / f).exists()}
            if (i and not present) or (only is not None and spec["code"] not in only):
                continue
            code = spec["code"]
            p, _ = Project.objects.get_or_create(code=code, defaults=dict(name=spec["name"], business_unit="Infrastructure BU"))
            for role, title, dept in TEAM:
                u = mk(f"{slug(title)}.{code.lower()}@aicc.example", f"{code} {title}", title, "Infrastructure BU")
                if not ProjectMembership.objects.filter(project=p, user=u).exists():
                    ProjectMembership.objects.create(project=p, user=u, role=role, department=dept)
            projects.append((p, spec, present))
        self._department_accounts([p for p, _, _ in projects], pw)
        for title, g, bu, dept in GLOBAL if only is None else []:
            mk(f"{slug(title)}@aicc.example", title, title, bu, g, dept)
        if os.getenv("ADMIN_EMAIL") and os.getenv("ADMIN_PASSWORD"):
            a, created = User.objects.get_or_create(email=os.getenv("ADMIN_EMAIL").lower(), defaults=dict(full_name="Administrator", global_role="ADMIN", is_staff=True, is_superuser=True))
            if created:
                a.set_password(os.getenv("ADMIN_PASSWORD"))
                a.save()
        self.stdout.write(f"Users: {User.objects.count()} · memberships: {ProjectMembership.objects.count()}")
        if generated:
            self.stdout.write(self.style.WARNING(f"DEMO_PASSWORD was not set — new role accounts use this one-time password: {pw}"))

        for p, spec, present in projects:
            if not present:
                self.stdout.write(f"{p.code}: no Excel file in {data} — import the files in Data import.")
                continue
            if p.plan_versions.exists():
                continue
            pd = User.objects.get(email=f"project.director.{p.code.lower()}@aicc.example")
            for kind in ("ms", "4m", "4w"):   # master schedule first (baseline), then the month, then the week
                if kind not in present:
                    continue
                # the same read-only reader as uploads: low memory (fits a 512 MB instance), hidden sheets / columns still known
                with open(present[kind], "rb") as fh:          # the reader streams from the file: keep it open while importing
                    wb = open_workbook(fh)
                    # the file's own data date (earliest start of the activities not started) for the 4-month check
                    dd = parse_plan(wb, kind, spec.get("sheet"))["data_date"] if kind == "4m" and spec["enforce"] else None
                    info = import_plan(p, pd, "PD", wb, present[kind].name, kind, baseline=kind == "ms", enforce=spec["enforce"],
                                       data_date=dd.isoformat() if dd else None, sheet=spec.get("sheet"))
                    wb.close()
                self.stdout.write(f"{p.code} {info['kind_label']} ({info['period_label']}): {info['rows']} activities")
            self._controls(p)
        self.stdout.write(self.style.SUCCESS("Initial load complete."))

    def _controls(self, p):
        """Constraint register from the imported files only (the importers already ran it; this reports the result)."""
        from apps.controls import services as cs
        r = cs.sync_all(p)["register"]
        self.stdout.write(f"{p.code} constraints: {p.constraints.count()} — look-ahead Controlled/Uncontrolled activities {r.get('activities', 0)}")

    def _department_accounts(self, projects, pw):
        """A Site Department account on each project for every active department that has nobody there yet."""
        from apps.accounts import roles as R
        from apps.core import departments as departments_mod
        from apps.core.services import department_team
        n = 0
        depts = departments_mod.departments()
        for p in projects:
            for d in depts:
                if department_team(p, d).exists():
                    continue
                title = department_title(d)
                email = f"{slug(title)}.{p.code.lower()}@aicc.example"
                u, created = User.objects.get_or_create(email=email, defaults=dict(username=email, full_name=f"{p.code} {title}", job_title=title,
                                                                                   business_unit=p.business_unit or "Infrastructure BU"))
                if created:
                    u.set_password(pw)
                    u.save()
                ProjectMembership.objects.update_or_create(project=p, user=u, defaults={"role": "SITE", "department": d})
                n += 1
        return n
