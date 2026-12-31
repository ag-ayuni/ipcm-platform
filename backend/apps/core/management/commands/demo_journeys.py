"""Training and demonstration environments only (6.19).

Walks one project through the two cycles shown in Guided journeys, with the project's own accounts and through the same
services the screens use — nothing is written around the rules:

  A. a Procurement constraint (or --department) → action date set by the PCM → task by the department → two subtasks →
     progress → 100 % → closure request → the PCM confirms → constraint closed and its work released;
  B. the PCM sends the look-ahead confirmation request → the PD confirms the look-ahead → the PM classifies a few No Issue
     activities (Confirmed / Not Confirmed) → the PCM returns one to the PM and classifies one as a Controllable constraint.

Each part runs once per project (skipped when the project already went through it). Never run it on a live project.

    python manage.py demo_journeys --project IMR [--department Procurement] [--only a|b]
"""
import datetime as dt

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.core.access import can
from apps.core.models import Project
from apps.core.services import department_team


class Command(BaseCommand):
    help = "Demonstration only: run the Guided journeys (task closure cycle and No Issue confirmation cycle) on one project."

    def add_arguments(self, parser):
        parser.add_argument("--project", required=True, help="Project code, e.g. IMR")
        parser.add_argument("--department", default="Procurement")
        parser.add_argument("--only", choices=("a", "b"))

    def handle(self, *args, **o):
        p = Project.objects.filter(code=o["project"]).first()
        if not p:
            raise CommandError(f"No project {o['project']}.")
        if o["only"] != "b":
            self.stdout.write(self.part_a(p, o["department"]))
        if o["only"] != "a":
            self.stdout.write(self.part_b(p))

    # -------------------------------------------------------------- helpers
    @staticmethod
    def _one(p, perm, role=None):
        for m in p.memberships.filter(user__is_active=True).select_related("user").order_by("id"):
            if can(m.role, perm) and (role is None or m.role == role):
                return m.user, m.role
        return None, None

    # -------------------------------------------------------------- A. task closure cycle
    def part_a(self, p, dept):
        from apps.controls import services as svc, tasks as T, workflow as wf
        cs = p.constraints.filter(owner_party=dept)
        if cs.filter(status="closed", requests__kind="tasks", requests__decision="confirmed").exists():
            return f"A: {p.code} already has a {dept} constraint closed through its tasks — skipped."
        c = cs.filter(status="open", tasks__isnull=True).order_by("-v4m", "number").first()
        if not c:
            return f"A: no open {dept} constraint without tasks on {p.code} — skipped."
        pcm, pcm_role = self._one(p, "manage_constraints")
        team = [u for u in department_team(p, dept)]
        creator = next((u for u in team if can(p.memberships.get(user=u).role, "manage_tasks")), None)
        if not (pcm and creator):
            return f"A: {p.code} needs a PCM and a {dept} account allowed to create tasks — skipped."
        role = p.memberships.get(user=creator).role
        assignee = next((u for u in team if u != creator), creator)
        t0 = timezone.localdate()
        if not c.required_by or c.required_by < t0:
            svc.update(c, {"required_by": (t0 + dt.timedelta(days=21)).isoformat()}, pcm, pcm_role)
            c.refresh_from_db()
        n_open = c.lines.filter(status="open").count()
        t = T.create(c, {"title": f"Clear {c.title} for the {n_open} held activities", "assignee": assignee.id, "priority": "High",
                         "due_date": (c.required_by - dt.timedelta(days=2)).isoformat(), "start_date": t0.isoformat(),
                         "description": f"Clear {c.number} ({c.title}) before its action date so that the {n_open} activities it holds can start."},
                     creator, role)
        end = t.due_date
        s1 = T.add_subtask(t, {"title": "Issue the requests for quotation and evaluate the offers", "assignee": assignee.id, "weight": 2,
                               "start_date": t0.isoformat(), "due_date": end.isoformat()}, assignee, role)
        s2 = T.add_subtask(t, {"title": "Award, sign and confirm delivery / mobilisation on site", "assignee": creator.id, "weight": 1,
                               "start_date": t0.isoformat(), "due_date": end.isoformat()}, assignee, role)
        T.update_subtask(s1, {"progress": 50, "note": "Requests for quotation issued; offers received and under evaluation"}, assignee, role)
        T.update_subtask(s1, {"progress": 100, "note": "Evaluation completed and approved", "completed_date": t0.isoformat()}, assignee, role)
        T.update_subtask(s2, {"progress": 100, "note": "Order / subcontract signed; delivery and mobilisation confirmed", "completed_date": t0.isoformat()}, creator, role)
        t.refresh_from_db()
        T.progress(t, {"progress": 100, "completed_date": t0.isoformat(),
                       "note": "All subtasks completed: award signed and delivery / mobilisation confirmed — the held activities can start."}, assignee, role)
        c.refresh_from_db()
        wf.decide(c, {"decision": "confirmed", "note": "Evidence reviewed — confirmed; the work is released."}, pcm, pcm_role)
        c.refresh_from_db()
        return f"A: {c.number} {c.title} — task {t.number} completed, closure confirmed by {pcm.full_name}; status {c.status}."

    # -------------------------------------------------------------- B. No Issue confirmation cycle
    def part_b(self, p):
        from apps.lookahead import noissue as NI
        from apps.lookahead.models import Activity
        if p.la_confirmations.exists():
            return f"B: {p.code} already has a look-ahead confirmation request — skipped."
        pcm, pcm_role = self._one(p, "request_confirmation")
        pd, pd_role = self._one(p, "confirm_lookahead")
        pm, pm_role = self._one(p, "confirm_no_issue")
        if not (pcm and pd and pm):
            return f"B: {p.code} needs a PCM, a PD and a PM — skipped."
        NI.request_confirmation(p, pcm, pcm_role, "Please confirm the No Issue activities of the current look-ahead.")
        NI.confirm_lookahead(p, pd, pd_role, "Look-ahead reviewed with the site team — confirmed.")
        acts = list(Activity.objects.filter(project=p, status="No Issue", ni_state="pending", in_4w=True, v4m__gt=0).order_by("-v4m", "activity_id")[:6])
        if len(acts) < 3:
            return "B: request sent; too few No Issue activities in the 4-week look-ahead to classify — stopped."
        ok, nc = acts[:-2], acts[-2:]
        NI.classify(p, ok, "confirmed", "", pm, pm_role)
        NI.classify(p, nc, "not_confirmed", "Material approval and delivery for this activity are not confirmed for the planned start.", pm, pm_role)
        rv, rv_role = self._one(p, "review_no_issue")
        nc = [Activity.objects.get(pk=a.pk) for a in nc]
        NI.review(p, [nc[0]], "return", {"note": "Check with the Procurement Engineer — the delivery note was issued last week."}, rv, rv_role)
        NI.review(p, [nc[1]], "classify", {"control": "Controlled", "column": "mat", "action_date": (timezone.localdate() + dt.timedelta(days=14)).isoformat(),
                                          "note": "Material approval pending — Procurement to secure the approval and the delivery before the action date."}, rv, rv_role)
        return f"B: {p.code} — {len(ok)} confirmed, 1 returned to the PM, 1 classified as a Controllable constraint."
