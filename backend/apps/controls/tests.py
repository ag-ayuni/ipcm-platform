"""Project controls: constraint register, lifecycle and synchronisation."""
import os as _os
_os.environ.setdefault("DEMO_PASSWORD", "IPCM@2026")   # test accounts only

import datetime as dt
import io

from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.controls import services as svc
from apps.controls.models import Constraint, ConstraintLine
from apps.core.models import Project
from apps.lookahead.models import CKEYS, Activity
from apps.lookahead.tests import needs_files


@needs_files
class ControlsFlows(APITestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def setUp(self):
        from apps.lookahead.tests import relax_import_checks
        relax_import_checks()
        from django.core.cache import cache
        cache.clear()
        self.imr = Project.objects.get(code="IMR")
        self.base = f"/api/projects/{self.imr.pk}/controls"

    def login(self, email):
        r = self.client.post("/api/auth/login/", {"email": email, "password": "IPCM@2026"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + r.data["access"])

    def _active(self):
        from django.db.models import Q
        return Activity.objects.filter(Q(in_4w=True) | Q(in_4m=True), project=self.imr, status__in=("Controlled", "Uncontrolled")).exclude(activity_status="Completed")

    def test_one_constraint_per_column_and_remarks_one_line_per_activity(self):
        from apps.lookahead.models import CKEYS
        active = list(self._active())
        lines = ConstraintLine.objects.filter(constraint__project=self.imr, constraint__source="register", status="open")
        # every active activity: one open line per ticked column (or one line when no column is ticked)
        self.assertEqual(lines.count(), sum(max(1, sum(1 for k in CKEYS if getattr(a, f"c_{k}"))) for a in active))
        self.assertEqual(set(lines.values_list("activity_id", flat=True)), {a.id for a in active})
        a = Activity.objects.get(project=self.imr, schedule="int", activity_id="SD-SA-2370")            # four columns ticked
        cons = self.imr.constraints.filter(lines__activity=a)
        self.assertEqual(set(cons.values_list("column", flat=True)), {"sub", "permits", "site", "commercial"})
        sub = cons.get(column="sub")
        self.assertEqual((sub.category, sub.owner_party, [x["item"] for x in sub.categories]), ("Procurement", "Procurement", ["Subcontractor (Procurement)"]))
        self.assertEqual(sub.title, "Subcontractor (Procurement)")
        # 6.7: one constraint per look-ahead constraint (and schedule) holding every activity that has it ticked, whatever its remarks
        same = [x for x in active if x.c_sub and x.schedule == "int"]
        self.assertEqual(sub.lines.filter(status="open").count(), len(same))
        self.assertEqual(float(sub.v4m), float(sum((x.v4m or 0) for x in same)))
        keys = list(self.imr.constraints.filter(source="register").values_list("schedule", "column"))
        self.assertEqual(len(keys), len(set(keys)))
        self.assertTrue(all(c.source_key.startswith(svc.KEY_PREFIX) for c in self.imr.constraints.filter(source="register")))
        k = svc.kpis(self.imr)
        self.assertEqual(k["lines"]["open"], lines.count())
        self.assertEqual(k["lines"]["activities_held"], len(active))
        self.assertIn("Subcontractor (Procurement)", [x["name"] for x in k["by_column"]])

    def test_release_activities_one_by_one_or_close_the_constraint(self):
        from django.db.models import Count, Q
        c = (self.imr.constraints.filter(source="register", status="open").annotate(n=Count("lines", filter=Q(lines__status="open")))
             .filter(n__gte=3).order_by("-n").first())
        ConstraintLine.objects.filter(constraint=c, status="closed").delete()          # keep this test to the open activities
        ls = list(c.lines.select_related("activity").order_by("id"))
        url = f"{self.base}/constraints/{c.id}"
        self.login("construction.manager.imr@aicc.example")
        self.assertEqual(self.client.post(f"{url}/close_line/", {"line": ls[0].id, "evidence": "x"}, format="json").status_code, 403)
        self.login("project.controls.manager.imr@aicc.example")
        self.assertEqual(self.client.post(f"{url}/close_line/", {"line": ls[0].id}, format="json").status_code, 400)              # evidence required
        r = self.client.post(f"{url}/close_line/", {"line": ls[0].id, "evidence": "Delivery note DN-1"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        c.refresh_from_db()
        ls[0].refresh_from_db()
        self.assertEqual((c.status, ls[0].status, ls[0].closed_how), ("open", "closed", "person"))
        self.assertEqual(ls[0].released_v4m, ls[0].activity.v4m or 0)                                  # its amount is released
        self.assertEqual(c.v4m, sum((l.activity.v4m or 0) for l in ls[1:]))                             # the constraint holds the rest
        d = self.client.get(f"{self.base}/management/", {"c": c.id}).data                              # open constraint: its closed activity stays listed
        k = d["constraints"]
        self.assertEqual(sum(x["closed"] for x in k), 1)
        self.assertAlmostEqual(sum(x["released_v4m"] for x in k), float(ls[0].activity.v4m or 0), places=2)
        svc.sync_register(self.imr)                                                                    # a person's release survives synchronisation
        ls[0].refresh_from_db()
        self.assertEqual(ls[0].status, "closed")
        # 6.18: the last open activities are not released by hand — they go with the closure (tasks → PCM confirmation)
        r = self.client.post(f"{url}/close_line/", {"lines": [l.id for l in ls[1:]], "evidence": "Delivery note DN-2"}, format="json")
        self.assertEqual(r.status_code, 400)
        c.refresh_from_db()
        self.assertEqual(c.status, "open")
        from apps.accounts.models import User
        pcm = User.objects.get(email="project.controls.manager.imr@aicc.example")
        svc.close_constraint(c, "Delivery note DN-2", timezone.localdate(), pcm, "PCM")      # what the PCM's confirmation does
        c.refresh_from_db()
        self.assertEqual((c.status, c.actual_date, svc.c_dict(c)["stage"]), ("closed", timezone.localdate(), "done"))
        # reopen (reason required): the activities released by a person come back
        self.assertEqual(self.client.post(f"{url}/reopen/", {}, format="json").status_code, 400)
        r = self.client.post(f"{url}/reopen/", {"note": "Partial delivery only"}, format="json")
        self.assertEqual(r.data["status"], "open")
        self.assertEqual(c.lines.filter(status="open").count(), len(ls))
        # no direct closure; the confirmed closure releases every activity
        self.assertEqual(self.client.post(f"{url}/close/", {"evidence": "All delivered"}, format="json").status_code, 400)
        svc.close_constraint(c, "All delivered", timezone.localdate(), pcm, "PCM")
        self.assertEqual(set(c.lines.values_list("closed_how", flat=True)), {"constraint"})
        d = self.client.get(f"{self.base}/management/", {"status": "closed", "c": c.id}).data
        self.assertEqual(sum(k["closed"] for k in d["constraints"]), len(ls))
        ks = d["constraints"]
        total = float(sum((l.activity.v4m or 0) for l in ls))
        self.assertAlmostEqual(sum(k["revenue_v4m"] for k in ks), total, places=2)                   # revenue amount of the constraint
        self.assertAlmostEqual(sum(k["released_v4m"] for k in ks), total, places=2)                  # all of it released
        self.assertEqual(self.client.get(f"{self.base}/management/", {"c": c.id}).data["totals"]["constraints"], 0)   # default: open constraints
        # performance: closed this week; its activities released this week
        p = self.client.get(f"{self.base}/performance/", {"at": svc.week_start(timezone.localdate()).isoformat()}).data
        self.assertGreaterEqual(p["sel"]["closed"], 1)
        self.assertGreaterEqual(p["sel"]["lines_released"], len(ls))

    def test_cleared_in_the_lookahead_closes_its_lines(self):
        a = Activity.objects.filter(project=self.imr, status="Uncontrolled", in_4w=True).first()
        before = list(ConstraintLine.objects.filter(activity=a, status="open").values_list("id", flat=True))
        self.assertTrue(before)
        self.login("project.director.imr@aicc.example")
        r = self.client.post(f"/api/projects/{self.imr.pk}/activities/{a.id}/pd-update/", {"changes": {"status": "No Issue", **{f"c_{k}": False for k in __import__("apps.lookahead.models", fromlist=["CKEYS"]).CKEYS}}, "note": "Cleared"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        ls = ConstraintLine.objects.filter(pk__in=before)
        self.assertEqual(set(ls.values_list("status", "closed_how")), {("closed", "source")})
        # a line cleared in the look-ahead cannot be reopened by hand
        l = ls.first()
        self.login("project.controls.manager.imr@aicc.example")
        self.assertEqual(self.client.post(f"{self.base}/constraints/{l.constraint_id}/reopen_line/", {"line": l.id, "note": "x"}, format="json").status_code, 400)

    def test_manual_constraint_needs_an_activity_two_states_no_cancel(self):
        a, b = Activity.objects.filter(project=self.imr, status="No Issue", in_4w=True)[:2]
        self.login("procurement.officer.imr@aicc.example")
        body = {"title": "Blocks not delivered", "category": "Procurement", "owner_party": "Procurement", "required_by": "2026-12-20"}
        r = self.client.post(f"{self.base}/constraints/", body, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("activities", r.data["errors"])                                         # at least one activity
        r = self.client.post(f"{self.base}/constraints/", {**body, "required_by": "", "activities": [a.id, b.id]}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        cid = r.data["id"]
        self.assertEqual(r.data["status"], "open")
        self.assertTrue(r.data["required_by"])
        d = self.client.get(f"{self.base}/constraints/{cid}/")
        self.assertEqual(sorted(x["id"] for x in d.data["activities"]), sorted([a.id, b.id]))
        # missing category is refused with a field message
        r2 = self.client.post(f"{self.base}/constraints/", {"title": "x", "owner_party": "Project Management", "activities": [a.id]}, format="json")
        self.assertEqual(r2.status_code, 400)
        self.assertIn("category", r2.data["errors"])
        # one activity can be unlinked, the last one cannot
        self.assertEqual(self.client.post(f"{self.base}/constraints/{cid}/link/", {"remove": [b.id]}, format="json").status_code, 200)
        self.assertEqual(self.client.post(f"{self.base}/constraints/{cid}/link/", {"remove": [a.id]}, format="json").status_code, 400)
        # the retired actions are gone; only the PD or PCM closes
        for act in ("cancel", "start", "resolve", "verify", "reject"):
            self.assertEqual(self.client.post(f"{self.base}/constraints/{cid}/{act}/", {"note": "x", "evidence": "x"}, format="json").status_code, 400, act)
        self.login("project.controls.manager.imr@aicc.example")
        r = self.client.post(f"{self.base}/constraints/{cid}/close/", {"evidence": "DN-118"}, format="json")     # 6.18: no direct closure
        self.assertEqual(r.status_code, 400)
        self.assertIn("Clearance Task Register", str(r.data))
        r = self.client.post(f"{self.base}/constraints/{cid}/escalate/", {"level": 2, "note": "Supplier needs HQ push"}, format="json")
        self.assertEqual(r.data["escalation"], 2)
        from apps.accounts.models import User
        svc.close_constraint(Constraint.objects.get(pk=cid), "Delivery note DN-118", timezone.localdate(),
                             User.objects.get(email="project.controls.manager.imr@aicc.example"), "PCM")
        r = self.client.get(f"{self.base}/constraints/{cid}/")
        self.assertEqual((r.data["status"], r.data["status_label"]), ("closed", "Closed"))
        self.assertEqual(self.client.patch(f"{self.base}/constraints/{cid}/", {"priority": "Low"}, format="json").status_code, 400)   # reopen first
        # the Planner is read-only; portfolio is read-only
        self.login("planner.imr@aicc.example")
        self.assertEqual(self.client.patch(f"{self.base}/constraints/{cid}/", {"priority": "Low"}, format="json").status_code, 403)
        self.login("vp.of.project.management@aicc.example")
        self.assertEqual(self.client.post("/api/projects/0/controls/constraints/", {"title": "x"}, format="json").status_code, 403)

    def test_kpis_and_portfolio(self):
        self.login("project.director.imr@aicc.example")
        k = self.client.get(f"{self.base}/constraints/stats/").data
        self.assertGreater(k["open"], 0)
        self.assertEqual(k["readiness"]["activities"], 457)
        self.assertEqual(len(k["timeline"]), 9)
        self.assertNotIn("ppc", k)
        self.assertEqual(self.client.get(f"{self.base}/planning/").status_code, 404)   # the Planning & controls page was removed in v4.2
        self.login("vp.of.project.management@aicc.example")
        all_ = self.client.get("/api/projects/0/controls/constraints/stats/").data
        self.assertGreaterEqual(all_["open"], k["open"])
        r = self.client.get("/api/projects/0/controls/constraints/?status=overdue&page_size=5")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(all(x["overdue"] for x in r.data["results"]))

    def test_management_constraint_then_activities(self):
        """6.7: Constraints Management has two levels — constraint → activities; each activity carries the constraint's own
        remarks and action date. The general Remarks / Action Date of the file are not used."""
        acts = list(self._active().filter(schedule="int").order_by("activity_id")[:5])
        Activity.objects.filter(pk__in=[a.pk for a in acts]).update(**{f"c_{k}": False for k in CKEYS})
        rem = ["Rebar from supplier", "Steel mesh", "", "Rebar from supplier", "Formwork"]           # test-only values
        for i, (a, r) in enumerate(zip(acts, rem)):
            Activity.objects.filter(pk=a.pk).update(c_mat=True, r_mat=r, d_mat=dt.date(2026, 8, 10 + i), remarks="A general remark — ignored",
                                                    action_date=dt.date(2026, 1, 1))
        svc.sync_register(self.imr)
        manual_act = Activity.objects.filter(project=self.imr, status="No Issue", in_4w=True).first()
        self.login("project.controls.manager.imr@aicc.example")
        self.client.post(f"{self.base}/constraints/", {"title": "Access gate closed", "category": "Access", "owner_party": "PM", "activities": [manual_act.id]}, format="json")
        d = self.client.get(f"{self.base}/management/").data
        self.assertNotIn("groups", d)
        mats = [k for k in d["constraints"] if k["column"] == "mat" and k["schedule"] == "int"]
        self.assertEqual(len(mats), 1)                                                       # one constraint, whatever the remarks
        mat = mats[0]
        self.assertEqual((mat["title"], mat["owner_party"]), ("Material (Procurement)", "Procurement"))
        lines = {x["activity_id"]: x for x in mat["lines"]}
        self.assertTrue({a.activity_id for a in acts} <= set(lines))
        self.assertEqual([lines[a.activity_id]["remarks"] for a in acts], rem)               # each activity: its own remarks …
        self.assertEqual(lines[acts[4].activity_id]["action_date"], "2026-08-14")            # … and its own action date (not 2026-01-01)
        self.assertNotIn("no_remarks", mat)                                                  # 6.7.1: no “without remarks” count
        self.assertIn("Access gate closed", [k["title"] for k in d["constraints"] if k["column"] == "manual"])
        self.assertEqual(d["totals"]["constraints"], len(d["constraints"]))
        self.assertNotIn("without_remarks", d["totals"])
        crit = self.client.get(f"{self.base}/management/", {"critical": "1"}).data
        self.assertEqual(crit["totals"]["critical"], crit["totals"]["activities"])
        # search finds an activity by the remarks of its constraint, and a constraint by its C-number
        q = self.client.get(f"{self.base}/management/", {"q": "steel mesh"}).data
        self.assertEqual({x["activity_id"] for k in q["constraints"] for x in k["lines"]} & {a.activity_id for a in acts}, {acts[1].activity_id})
        self.assertEqual(self.client.get(f"{self.base}/management/", {"q": mat["number"]}).data["totals"]["constraints"], 1)
        r = self.client.get(f"/api/reports/{self.imr.pk}/constraints-management.xlsx")
        self.assertEqual(r.status_code, 200)
        from openpyxl import load_workbook
        wb = load_workbook(io.BytesIO(b"".join(r.streaming_content) if r.streaming else r.content))
        self.assertEqual(wb.sheetnames, ["Constraints", "By responsible party", "Activities"])
        hdr = [c.value for c in wb["Activities"][1]]
        self.assertIn("Remarks for the constraint", hdr)
        self.assertNotIn("Remarks", hdr)
        self.assertEqual(self.client.get(f"{self.base}/actions/").status_code, 404)

    def test_constraint_clearance_performance_periods_and_comparison(self):
        from apps.controls.services import week_start
        t = timezone.localdate()
        cur = week_start(t)
        last = cur - dt.timedelta(weeks=1)
        cs = list(self.imr.constraints.filter(source="register", status="open", control__in=("Controlled", "Uncontrolled")).order_by("number")[:3])
        # c0: due last week, cleared on time last week · c1: due last week, cleared after it · c2: still open
        for c, req in zip(cs, (last + dt.timedelta(days=3), last + dt.timedelta(days=1), last + dt.timedelta(days=2))):
            Constraint.objects.filter(pk=c.pk).update(date_identified=cur - dt.timedelta(weeks=3), required_by=req)
        Constraint.objects.filter(pk=cs[0].pk).update(status="closed", actual_date=last + dt.timedelta(days=2))
        Constraint.objects.filter(pk=cs[1].pk).update(status="closed", actual_date=cur)
        self.login("project.director.imr@aicc.example")
        d = self.client.get(f"{self.base}/performance/").data                       # weekly, last complete week vs the week before
        self.assertEqual((d["period"], d["sel"]["start"], d["cmp"]["start"]), ("week", last.isoformat(), (last - dt.timedelta(weeks=1)).isoformat()))
        w = d["sel"]
        self.assertGreaterEqual(w["due"], 3)
        self.assertGreaterEqual(w["removed_on_time"], 1)                            # c0
        self.assertEqual(w["crr"], round(100 * w["removed_on_time"] / w["due"], 1))
        self.assertEqual(len(d["periods"]), 12)
        self.assertEqual(d["target"], 80)
        self.assertEqual(sum(p["total"] for p in d["parties"]), d["overall"]["constraints"])
        self.assertTrue(all(len(p["trend"]) == 12 and "sel" in p and "cmp" in p for p in d["parties"] + d["constraints"]))
        # any period against any other
        far = cur - dt.timedelta(weeks=5)
        d2 = self.client.get(f"{self.base}/performance/", {"at": cur.isoformat(), "compare": far.isoformat(), "n": 8}).data
        self.assertEqual((d2["sel"]["start"], d2["cmp"]["start"], len(d2["periods"])), (cur.isoformat(), far.isoformat(), 8))
        self.assertTrue(d2["sel"]["to_date"] or d2["sel"]["end"] == t.isoformat())
        # monthly
        m = self.client.get(f"{self.base}/performance/", {"period": "month"}).data
        self.assertEqual(m["period"], "month")
        self.assertEqual(m["sel"]["start"][8:], "01")
        self.assertEqual(len(m["periods"]), 6)
        self.assertEqual(self.client.get(f"{self.base}/performance/", {"at": (t + dt.timedelta(days=40)).isoformat()}).status_code, 400)
        self.assertEqual(self.client.get(f"/api/reports/{self.imr.pk}/performance.xlsx", {"period": "month"}).status_code, 200)
        self.assertEqual(self.client.get(f"/api/reports/{self.imr.pk}/performance.xlsx").status_code, 200)
        self.login("system.administrator@aicc.example")
        self.assertEqual(self.client.put("/api/settings/", {"crr_target": 150}, format="json").status_code, 400)
        self.assertEqual(self.client.put("/api/settings/", {"crr_target": 85}, format="json").data["crr_target"], 85)

    def test_retired_log_modules_are_gone(self):
        self.login("project.director.imr@aicc.example")
        for url in (f"/api/projects/{self.imr.pk}/engineering/", f"/api/projects/{self.imr.pk}/procurement/dashboard/",
                    f"/api/projects/{self.imr.pk}/log-versions/", f"/api/reports/{self.imr.pk}/engineering.xlsx", f"/api/reports/{self.imr.pk}/procurement.xlsx"):
            self.assertEqual(self.client.get(url).status_code, 404, url)
        meta = self.client.get("/api/meta/").data
        self.assertNotIn("log_constraints", meta["settings"])
        self.assertFalse(self.imr.constraints.exclude(source__in=("register", "manual")).exists())
        r = self.client.post(f"/api/projects/{self.imr.pk}/imports/", {"file": io.BytesIO(b"x"), "kind": "eng", "preview": "1"}, format="multipart")
        self.assertEqual(r.status_code, 400)

    def test_upgrade_rebuilds_per_constraint_and_keeps_closures(self):
        from apps.controls.models import Constraint as C
        c = self.imr.constraints.filter(source="register", status="open").first()
        l = c.lines.filter(status="open").first()
        from apps.accounts.models import User
        svc.act(c, "close_line", {"line": l.id, "evidence": "DN-9"}, User.objects.get(email="project.controls.manager.imr@aicc.example"), "PCM")
        aid, col = l.activity_id, c.column
        C.objects.filter(pk=c.pk).update(owner_party="Site team", priority="High")
        # turn the keys into the 6.6 form (one constraint per constraint and remark)
        for x in C.objects.filter(project=self.imr, source="register"):
            p = x.source_key.split("|")
            C.objects.filter(pk=x.pk).update(source_key=f"con|{p[1]}|{p[2]}|remark")
        r = svc.sync_register(self.imr)                                                                # detects the old keys → rebuild
        self.assertFalse(C.objects.filter(project=self.imr, source="register").exclude(source_key__startswith=svc.KEY_PREFIX).exists())
        new = C.objects.get(project=self.imr, source="register", schedule=c.schedule, column=c.column, source_key=c.source_key)
        self.assertEqual((new.number, new.owner_party, new.priority), (c.number, "Site team", "High"))   # the work on it is kept
        self.assertTrue(r["constraints"] > 0)
        moved = ConstraintLine.objects.get(constraint__project=self.imr, constraint__column=col, activity_id=aid, constraint__source="register")
        self.assertEqual((moved.status, moved.closed_how, moved.evidence), ("closed", "person", "DN-9"))


@needs_files
class ConstraintWorkflowTests(APITestCase):
    """6.14: department requests (closure, Not Our Responsibility), PCM decisions, reminders, escalations — in-app notifications."""
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def setUp(self):
        from apps.lookahead.tests import relax_import_checks
        relax_import_checks()
        from django.core.cache import cache
        cache.clear()
        self.imr = Project.objects.get(code="IMR")
        self.base = f"/api/projects/{self.imr.pk}/controls"

    def login(self, email):
        r = self.client.post("/api/auth/login/", {"email": email, "password": "IPCM@2026"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + r.data["access"])

    def _c(self, dept):
        from django.db.models import Count, Q
        return (self.imr.constraints.filter(source="register", status="open", owner_party=dept).annotate(n=Count("lines", filter=Q(lines__status="open")))
                .filter(n__gte=1).order_by("-n").first())

    def _u(self, email):
        from apps.accounts.models import User
        return User.objects.get(email=email)

    def test_closure_request_decided_as_no_issue_releases_the_work(self):
        from apps.core.models import Notification
        c = self._c("Procurement")
        url = f"{self.base}/constraints/{c.id}"
        self.login("engineering.coordinator.imr@aicc.example")                  # Technical: not its department
        self.assertEqual(self.client.post(f"{url}/request_closure/", {"note": "x"}, format="json").status_code, 403)
        self.login("procurement.officer.imr@aicc.example")
        self.assertEqual(self.client.post(f"{url}/request_closure/", {}, format="json").status_code, 400)
        r = self.client.post(f"{url}/request_closure/", {"note": "Delivery note DN-501"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(self.client.post(f"{url}/request_closure/", {"note": "again"}, format="json").status_code, 400)   # one at a time
        d = self.client.get(f"{url}/").data["workflow"]
        self.assertEqual((d["pending"]["kind"], d["can_request"], d["can_decide"]), ("closure", False, False))
        pcm, pd, pm = (self._u(f"{x}.imr@aicc.example") for x in ("project.controls.manager", "project.director", "project.manager"))
        self.assertTrue(Notification.objects.filter(user=pcm, cc=False, title__contains="closure request").exists())
        self.assertTrue(Notification.objects.filter(user=pd, cc=True, title__contains="closure request").exists())
        # only the PCM decides
        self.login("project.director.imr@aicc.example")
        self.assertEqual(self.client.post(f"{url}/decide/", {"decision": "no_issue"}, format="json").status_code, 403)
        self.login("project.controls.manager.imr@aicc.example")
        self.assertTrue(any(x["id"] == c.id for x in self.client.get("/api/inbox/").data["requests"]))
        held = list(c.lines.filter(status="open").select_related("activity"))
        r = self.client.post(f"{url}/decide/", {"decision": "no_issue", "note": "Verified on site"}, format="json")
        self.assertEqual((r.status_code, r.data["status"]), (200, "closed"))
        self.assertEqual(c.lines.filter(status="open").count(), 0)
        for l in held:
            l.activity.refresh_from_db()
            self.assertFalse(getattr(l.activity, f"c_{c.column}"))
        freed = [l.activity for l in held if not any(getattr(l.activity, f"c_{k}") for k in CKEYS)]
        self.assertTrue(all(a.status == "No Issue" for a in freed))
        # decision → the department (To) and PD (CC); revenue release → PD and PM (To), PCM (CC)
        po = self._u("procurement.officer.imr@aicc.example")
        self.assertTrue(Notification.objects.filter(user=po, title__contains="decided").exists())
        if sum(float(l.activity.v4m or 0) + float(l.activity.v4w or 0) for l in held):
            self.assertTrue(Notification.objects.filter(user=pm, cc=False, title__contains="revenue released").exists())
            self.assertTrue(Notification.objects.filter(user=pcm, cc=True, title__contains="revenue released").exists())
        self.assertFalse(Notification.objects.filter(title__contains="revenue released", user=po).exists())

    def test_reclassify_uncontrollable_or_controllable_and_transfer(self):
        c = self._c("Procurement")
        url = f"{self.base}/constraints/{c.id}"
        self.login("procurement.officer.imr@aicc.example")
        self.client.post(f"{url}/request_closure/", {"note": "Supplier says delivered"}, format="json")
        self.login("project.controls.manager.imr@aicc.example")
        self.assertEqual(self.client.post(f"{url}/decide/", {"decision": "reassigned"}, format="json").status_code, 400)   # not a closure decision
        r = self.client.post(f"{url}/decide/", {"decision": "uncontrolled", "note": "Outside party"}, format="json")
        self.assertEqual((r.data["status"], r.data["control"]), ("open", "Uncontrolled"))
        self.assertTrue(all(l.activity.status == "Uncontrolled" for l in c.lines.filter(status="open").select_related("activity")))
        self.login("procurement.officer.imr@aicc.example")
        self.client.post(f"{url}/request_closure/", {"note": "Now delivered"}, format="json")
        self.login("project.controls.manager.imr@aicc.example")
        day = (timezone.localdate() + dt.timedelta(days=5)).isoformat()
        self.assertEqual(self.client.post(f"{url}/decide/", {"decision": "controlled"}, format="json").status_code, 400)   # department needed
        r = self.client.post(f"{url}/decide/", {"decision": "controlled", "to_department": "Interface", "required_by": day}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        c.refresh_from_db()
        self.assertEqual((c.status, c.control, c.owner_party, c.required_by.isoformat(), c.required_manual), ("open", "Controlled", "Interface", day, True))
        self.assertTrue(all(l.activity.status == "Controlled" for l in c.lines.filter(status="open").select_related("activity")))

    def test_not_ours_within_three_days_and_reassignment(self):
        from apps.core.models import Notification
        c = self._c("Procurement")
        url = f"{self.base}/constraints/{c.id}"
        Constraint.objects.filter(pk=c.pk).update(assigned_at=timezone.now() - dt.timedelta(days=4))
        self.login("procurement.officer.imr@aicc.example")
        self.assertEqual(self.client.post(f"{url}/not_ours/", {"note": "Design issue"}, format="json").status_code, 400)   # after three days
        Constraint.objects.filter(pk=c.pk).update(assigned_at=timezone.now() - dt.timedelta(days=1))
        self.assertEqual(self.client.post(f"{url}/not_ours/", {}, format="json").status_code, 400)                         # justification
        self.assertEqual(self.client.post(f"{url}/not_ours/", {"note": "Waiting for IFC drawings — Technical"}, format="json").status_code, 200)
        self.login("project.controls.manager.imr@aicc.example")
        self.assertEqual(self.client.post(f"{url}/decide/", {"decision": "reassigned", "to_department": "Procurement"}, format="json").status_code, 400)
        r = self.client.post(f"{url}/decide/", {"decision": "reassigned", "to_department": "Technical", "note": "Agreed"}, format="json")
        self.assertEqual((r.status_code, r.data["owner_party"]), (200, "Technical"))
        tech = self._u("engineering.coordinator.imr@aicc.example")
        self.assertTrue(Notification.objects.filter(user=tech, title__contains="assigned to Technical").exists())
        # the new department has three days of its own; a rejected request stays with the department
        self.login("engineering.coordinator.imr@aicc.example")
        self.assertEqual(self.client.post(f"{url}/not_ours/", {"note": "Procurement item"}, format="json").status_code, 200)
        self.login("project.controls.manager.imr@aicc.example")
        self.assertEqual(self.client.post(f"{url}/decide/", {"decision": "rejected"}, format="json").status_code, 400)
        r = self.client.post(f"{url}/decide/", {"decision": "rejected", "note": "Drawings are Technical's"}, format="json")
        self.assertEqual(r.data["owner_party"], "Technical")

    def test_reminders_overdue_escalation_and_head_office(self):
        from apps.controls import workflow as wf
        from apps.core.models import Notification
        t = timezone.localdate()
        c = self._c("Technical")
        Constraint.objects.filter(pk=c.pk).update(required_by=t + dt.timedelta(days=5), required_manual=True)
        tech, focal, hod = (self._u(e) for e in ("engineering.coordinator.imr@aicc.example", "focal.point.technical@aicc.example",
                                                 "head.of.technical.department@aicc.example"))
        self.assertEqual(wf.reminders(t)["r7"] >= 1, True)
        self.assertTrue(Notification.objects.filter(user=tech, title__contains=f"{c.number} due in 5 days").exists())
        self.assertEqual(wf.reminders(t)["r7"], 0)                                     # once
        Constraint.objects.filter(pk=c.pk).update(required_by=t + dt.timedelta(days=1))
        wf.reminders(t)
        self.assertTrue(Notification.objects.filter(user=focal, title__contains="final reminder").exists())
        Constraint.objects.filter(pk=c.pk).update(required_by=t - dt.timedelta(days=2))
        wf.reminders(t)
        self.assertTrue(Notification.objects.filter(user=hod, cc=False, title__contains="overdue 2 days").exists())
        self.assertTrue(Notification.objects.filter(user=focal, cc=True, title__contains="overdue 2 days").exists())
        sup = self._u("head.office.management@aicc.example")
        self.assertTrue(Notification.objects.filter(user=sup, cc=True, title__contains="overdue 2 days").exists())
        # Head of Department: sees the department only, escalates its overdue constraints by hand
        self.login("head.of.technical.department@aicc.example")
        lst = self.client.get(f"{self.base}/constraints/", {"page_size": 200}).data
        self.assertEqual({x["owner_party"] for x in lst["results"]}, {"Technical"})
        other = self._c("Procurement")
        self.assertEqual(self.client.get(f"{self.base}/constraints/{other.id}/").status_code, 404)
        self.assertEqual(self.client.post(f"{self.base}/constraints/{c.id}/escalate/", {"note": "Need IFC"}, format="json").status_code, 200)
        c.refresh_from_db()
        self.assertEqual(c.escalation, 1)
        Constraint.objects.filter(pk=other.pk).update(required_by=t - dt.timedelta(days=3))
        self.assertEqual(self.client.post(f"{self.base}/constraints/{other.id}/escalate/", {"note": "x"}, format="json").status_code, 404)
        self.assertEqual(self.client.post(f"{self.base}/constraints/{c.id}/close/", {"evidence": "x"}, format="json").status_code, 400)
        # the sweep runs it all once and records when
        from apps.core import sweep
        res = sweep.run(force=True)
        self.assertIn("overdue", res)

    def test_department_mapping_aliases_and_validation(self):
        from apps.core import departments as D
        from apps.core.models import SystemSetting
        self.assertEqual(D.normalize("Engineering"), "Technical")
        self.assertEqual(D.normalize("contractual & commercial"), "Commercial")
        self.assertTrue(set(D.defaults().values()) <= set(D.departments()))        # every column maps to a department
        c = self._c("Technical")
        url = f"{self.base}/constraints/{c.id}/"
        self.login("project.controls.manager.imr@aicc.example")
        self.assertEqual(self.client.patch(url, {"owner_party": "Somebody"}, format="json").status_code, 400)
        r = self.client.patch(url, {"owner_party": "Engineering"}, format="json")          # the former name maps to Technical
        self.assertEqual((r.status_code, r.data["owner_party"]), (200, "Technical"))
        # administrators change where a column goes; open constraints still with the former department can move
        self.login("system.administrator@aicc.example")
        self.assertEqual(self.client.put("/api/settings/departments/", {"map": {"design": "Nobody"}}, format="json").status_code, 400)
        n_open = Constraint.objects.filter(project__is_active=True, source="register", column="design", status="open", owner_party="Technical").count()
        r = self.client.put("/api/settings/departments/", {"map": {"design": "Construction Management"}, "apply_open": True}, format="json")
        self.assertEqual((r.status_code, r.data["moved"]), (200, n_open))
        c.refresh_from_db()
        self.assertEqual(c.owner_party, "Construction Management")
        self.assertEqual(SystemSetting.get().department_map, {"design": "Construction Management"})
        self.assertEqual(D.for_column("design"), "Construction Management")
        cm = self._u("construction.manager.imr@aicc.example")
        from apps.core.models import Notification
        self.assertTrue(Notification.objects.filter(user=cm, title__contains=f"{c.number} assigned to Construction Management").exists())
        self.login("project.controls.manager.imr@aicc.example")
        self.assertEqual(self.client.get("/api/settings/departments/").status_code, 403)        # administrators only
        SystemSetting.objects.update(department_map={})
        SystemSetting.invalidate() if hasattr(SystemSetting, "invalidate") else None

    def test_department_edit_rights_comments_and_withdraw(self):
        from apps.core.models import Notification
        mine, other = self._c("Procurement"), self._c("Technical")
        self.login("procurement.officer.imr@aicc.example")
        self.assertEqual(self.client.patch(f"{self.base}/constraints/{other.id}/", {"conclusion": "x"}, format="json").status_code, 403)   # not its department
        self.assertEqual(self.client.patch(f"{self.base}/constraints/{mine.id}/", {"conclusion": "PO issued"}, format="json").status_code, 200)
        self.assertEqual(self.client.post(f"{self.base}/constraints/{other.id}/comment/", {"note": "FYI"}, format="json").status_code, 200)
        d = self.client.get(f"{self.base}/constraints/{other.id}/").data
        self.assertEqual((d["can_edit"], d["can_comment"]), (False, True))
        # withdraw: only the department that asked, before the PCM decides
        self.client.post(f"{self.base}/constraints/{mine.id}/request_closure/", {"note": "Delivered"}, format="json")
        self.login("engineering.coordinator.imr@aicc.example")
        self.assertEqual(self.client.post(f"{self.base}/constraints/{mine.id}/withdraw/", {}, format="json").status_code, 403)
        self.login("procurement.officer.imr@aicc.example")
        self.assertEqual(self.client.post(f"{self.base}/constraints/{mine.id}/withdraw/", {"note": "Missing delivery note"}, format="json").status_code, 200)
        self.assertFalse(mine.requests.filter(status="pending").exists())
        pcm = self._u("project.controls.manager.imr@aicc.example")
        self.assertTrue(Notification.objects.filter(user=pcm, title__contains="withdrawn").exists())
        # the Planner is read-only (no comments); the Focal Point comments on its department's constraints
        self.login("planner.imr@aicc.example")
        self.assertEqual(self.client.post(f"{self.base}/constraints/{mine.id}/comment/", {"note": "x"}, format="json").status_code, 403)
        self.login("focal.point.technical@aicc.example")
        self.assertEqual(self.client.post(f"{self.base}/constraints/{other.id}/comment/", {"note": "Following up with the site team"}, format="json").status_code, 200)
        self.assertEqual(self.client.patch(f"{self.base}/constraints/{other.id}/", {"conclusion": "x"}, format="json").status_code, 403)

    def test_notifications_simulate_emails_and_skip_the_actor(self):
        from django.core import mail
        from apps.core.models import EmailSetting, Notification
        c = self._c("Procurement")
        url = f"{self.base}/constraints/{c.id}"
        self.login("procurement.officer.imr@aicc.example")
        self.client.post(f"{url}/request_closure/", {"note": "Delivered"}, format="json")
        pcm, pd, po = (self._u(f"{x}.imr@aicc.example") for x in ("project.controls.manager", "project.director", "procurement.officer"))
        n = Notification.objects.filter(user=pcm, title__contains="closure request").latest("id")
        self.assertEqual((n.email_status, n.email_to, n.cc), ("simulated", pcm.email, False))
        self.assertEqual(Notification.objects.filter(user=pd, title__contains="closure request").latest("id").cc, True)
        self.assertFalse(Notification.objects.filter(user=po, title__contains="closure request").exists())     # not told of their own request
        # with e-mail on, the same notifications are e-mailed — CC marked "For information"
        es = EmailSetting.get()
        es.enabled, es.host, es.from_email = True, "smtp.example.com", "ipcm@aicc.example"
        es.save()
        mail.outbox = []
        self.login("project.controls.manager.imr@aicc.example")
        with self.settings(IPCM_EMAIL_ASYNC=False, IPCM_EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"), self.captureOnCommitCallbacks(execute=True):
            self.client.post(f"{url}/decide/", {"decision": "uncontrolled", "note": "Outside party"}, format="json")
        subj = {m.to[0]: m.subject for m in mail.outbox}
        self.assertIn(po.email, subj)
        self.assertTrue(subj[pd.email].startswith("[IPCM] For information:"))
        self.assertNotIn(pcm.email, subj)
        self.assertEqual(Notification.objects.filter(user=po, title__contains="decided").latest("id").email_status, "sent")
        es.enabled = False
        es.save()
        # the administrator's outbox lists them
        self.login("system.administrator@aicc.example")
        ob = self.client.get("/api/settings/email/outbox/").data
        self.assertTrue(ob["counts"].get("sent") and ob["counts"].get("simulated"))
        self.login("project.controls.manager.imr@aicc.example")
        self.assertEqual(self.client.get("/api/settings/email/outbox/").status_code, 403)

    def test_requests_reach_super_admin_without_a_pcm_and_inbox(self):
        from apps.accounts.models import ProjectMembership
        from apps.core.models import Notification
        ProjectMembership.objects.filter(project=self.imr, role="PCM").delete()
        c = self._c("Procurement")
        self.login("procurement.officer.imr@aicc.example")
        self.client.post(f"{self.base}/constraints/{c.id}/request_closure/", {"note": "Delivered"}, format="json")
        sup = self._u("head.office.management@aicc.example")
        self.assertTrue(Notification.objects.filter(user=sup, cc=False, title__contains="closure request").exists())
        self.login("head.office.management@aicc.example")
        self.assertTrue(any(x["id"] == c.id for x in self.client.get("/api/inbox/").data["requests"]))
        # the Head of Department's inbox: its department's open constraints
        self.login("head.of.technical.department@aicc.example")
        dep = self.client.get("/api/inbox/").data["department"]
        self.assertTrue(dep and all(x["department"] == "Technical" for x in dep))


@needs_files
class ConfigurableDepartmentsTests(APITestCase):
    """6.15: departments, the roles that work for them and the workflow timings are configured by administrators."""
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def setUp(self):
        from apps.lookahead.tests import relax_import_checks
        relax_import_checks()
        from django.core.cache import cache
        cache.clear()
        from apps.core import departments as D
        D.invalidate()
        self.imr = Project.objects.get(code="IMR")
        self.base = f"/api/projects/{self.imr.pk}/controls"

    def login(self, email):
        r = self.client.post("/api/auth/login/", {"email": email, "password": "IPCM@2026"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + r.data["access"])

    def _u(self, email):
        from apps.accounts.models import User
        return User.objects.get(email=email)

    def test_add_rename_everywhere_deactivate_delete(self):
        from apps.accounts.models import ProjectMembership
        from apps.core import departments as D
        from apps.core.models import SystemSetting
        self.login("project.controls.manager.imr@aicc.example")
        self.assertEqual(self.client.post("/api/departments/", {"name": "Logistics"}, format="json").status_code, 403)
        self.login("system.administrator@aicc.example")
        self.assertEqual(self.client.post("/api/departments/", {"name": "technical"}, format="json").status_code, 400)       # exists
        self.assertEqual(self.client.post("/api/departments/", {"name": "Engineering"}, format="json").status_code, 400)     # another name of Technical
        self.assertEqual(self.client.post("/api/departments/", {"name": "Logistics", "aliases": ["PM"]}, format="json").status_code, 400)
        r = self.client.post("/api/departments/", {"name": "Logistics", "aliases": ["Transport"], "description": "Site logistics"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertIn("Logistics", self.client.get("/api/meta/").data["departments"])
        self.assertEqual(D.normalize("transport"), "Logistics")
        # rename Technical → Design Management: constraints, people, requests, mapping follow; the former name still works
        tech = self.client.get("/api/departments/").data["departments"]
        tid = next(x["id"] for x in tech if x["name"] == "Technical")
        n_c = self.imr.constraints.filter(owner_party="Technical").count()
        r = self.client.patch(f"/api/departments/{tid}/", {"name": "Design Management"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertGreaterEqual(r.data["updated"], n_c)
        self.assertEqual(self.imr.constraints.filter(owner_party="Technical").count(), 0)
        self.assertEqual(self.imr.constraints.filter(owner_party="Design Management").count(), n_c)
        self.assertTrue(ProjectMembership.objects.filter(project=self.imr, department="Design Management").exists())
        self.assertEqual(self._u("focal.point.technical@aicc.example").department, "Design Management")
        self.assertEqual(D.for_column("design"), "Design Management")
        self.assertEqual(SystemSetting.get().department_map.get("design"), "Design Management")
        self.assertEqual(D.normalize("Technical"), "Design Management")
        self.assertEqual(D.normalize("Engineering"), "Design Management")
        # switched off: not offered for new assignments; deletion only when unused
        lid = r2 = self.client.get("/api/departments/").data["departments"]
        lid = next(x["id"] for x in r2 if x["name"] == "Logistics")
        self.client.patch(f"/api/departments/{lid}/", {"is_active": False}, format="json")
        self.assertNotIn("Logistics", self.client.get("/api/meta/").data["departments"])
        self.login("project.controls.manager.imr@aicc.example")
        c = self.imr.constraints.filter(status="open").first()
        self.assertEqual(self.client.patch(f"{self.base}/constraints/{c.id}/", {"owner_party": "Logistics"}, format="json").status_code, 400)
        self.login("system.administrator@aicc.example")
        self.assertEqual(self.client.delete(f"/api/departments/{tid}/").status_code, 400)        # in use
        self.assertEqual(self.client.delete(f"/api/departments/{lid}/").status_code, 204)

    def test_roles_department_scope_and_editable_builtins(self):
        from apps.accounts import roles as R
        from apps.accounts.models import ProjectMembership, User
        from apps.core.services import department_team
        self.login("system.administrator@aicc.example")
        self.assertEqual(self.client.post("/api/roles/", {"code": "QS", "name": "Quantity Surveyor", "scope": "project", "department_scope": "head_office"},
                                          format="json").status_code, 400)       # head office needs a global role
        r = self.client.post("/api/roles/", {"code": "QS", "name": "Quantity Surveyor", "scope": "project", "department_scope": "member",
                                              "permissions": ["edit_constraints", "request_closure"]}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        R.invalidate()
        self.assertIn("QS", self.client.get("/api/meta/").data["department_roles"])
        u = User.objects.create(username="qs1", email="qs1@aicc.example", full_name="Quantity Surveyor 1")
        self.assertEqual(self.client.post(f"/api/projects/{self.imr.pk}/team/", {"user_id": u.id, "role": "QS", "department": "Commercial"}, format="json").status_code, 200)
        self.assertEqual(ProjectMembership.objects.get(project=self.imr, user=u).department, "Commercial")
        self.assertIn(u, list(department_team(self.imr, "Commercial")))
        # built-in roles: permissions can change, defaults restore; nobody holding a permission is reported
        r = self.client.patch("/api/roles/PM/", {"permissions": []}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertIn("confirm_no_issue", [p["code"] for p in r.data["uncovered"]])
        self.assertTrue(r.data["customised"])
        r = self.client.patch("/api/roles/PM/", {"reset": True}, format="json")
        self.assertEqual((r.data["permissions"], r.data["customised"]), (["confirm_no_issue"], False))
        self.assertNotIn("confirm_no_issue", [p["code"] for p in r.data["uncovered"]])

    def test_workflow_timings(self):
        import datetime as dt
        from apps.controls import workflow as wf
        from apps.core.models import Notification, SystemSetting
        from apps.lookahead import noissue
        self.login("system.administrator@aicc.example")
        self.assertEqual(self.client.put("/api/settings/", {"reminder_days": "x"}, format="json").status_code, 400)
        r = self.client.put("/api/settings/", {"reminder_days": "10, 3", "not_ours_days": 5, "ni_confirm_hours": 48, "ni_auto_confirm": False,
                                                "overdue_escalation_days": 2}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        SystemSetting.invalidate()
        st = SystemSetting.get()
        self.assertEqual((st.reminders, st.not_ours_days, st.ni_confirm_hours, st.ni_auto_confirm), ([10, 3], 5, 48, False))
        t = timezone.localdate()
        c = self.imr.constraints.filter(status="open", owner_party="Technical").first()
        Constraint.objects.filter(pk=c.pk).update(required_by=t + dt.timedelta(days=9), assigned_at=timezone.now() - dt.timedelta(days=4))
        c.refresh_from_db()
        self.assertTrue(timezone.now() < wf.not_ours_until(c))           # five days now
        self.assertEqual(wf.reminders(t)["r7"] >= 1, True)               # inside the 10-day window
        tech = self._u("engineering.coordinator.imr@aicc.example")
        self.assertTrue(Notification.objects.filter(user=tech, title__contains=f"{c.number} due in 9 days").exists())
        Constraint.objects.filter(pk=c.pk).update(required_by=t - dt.timedelta(days=1))
        self.assertEqual(wf.reminders(t)["overdue"], 0)                  # escalation only after two days
        self.assertEqual(noissue.auto_confirm(timezone.now() + dt.timedelta(days=30)), 0)   # automatic confirmation switched off
        SystemSetting.objects.update(reminder_days=[], not_ours_days=3, ni_confirm_hours=24, ni_auto_confirm=True, overdue_escalation_days=1)
        SystemSetting.invalidate()


@needs_files
class TaskRegisterTests(APITestCase):
    """6.16 / 6.17: the responsible department turns its constraints into tasks (end on or before the action date), divides them
    into subtasks; the last completed task sends a closure request that the PCM confirms or returns."""
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def setUp(self):
        from apps.lookahead.tests import relax_import_checks
        relax_import_checks()
        from django.core.cache import cache
        cache.clear()
        self.imr = Project.objects.get(code="IMR")
        self.base = f"/api/projects/{self.imr.pk}/controls"
        self.t0 = timezone.localdate()

    def login(self, email):
        from django.core.cache import cache
        cache.clear()                      # many sign-ins in one test: keep the login throttle out of the way
        r = self.client.post("/api/auth/login/", {"email": email, "password": "IPCM@2026"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + r.data["access"])

    def _u(self, email):
        from apps.accounts.models import User
        return User.objects.get(email=email)

    def _c(self, dept="Procurement", days=20):
        from django.db.models import Count, Q
        c = (self.imr.constraints.filter(status="open", owner_party=dept).annotate(n=Count("lines", filter=Q(lines__status="open")))
             .filter(n__gte=1).order_by("-n").first())
        c.required_by, c.required_manual, c.required_source = self.t0 + dt.timedelta(days=days), True, "manual"
        c.save()
        return c

    def _d(self, n):
        return (self.t0 + dt.timedelta(days=n)).isoformat()

    PO, PCM, ENG = "procurement.officer.imr@aicc.example", "project.controls.manager.imr@aicc.example", "engineering.coordinator.imr@aicc.example"

    def test_department_creates_the_task_and_the_pcm_confirms_the_closure(self):
        from apps.core.models import Notification
        c = self._c()
        po = self._u(self.PO)
        body = {"constraint": c.id, "assignee": po.id, "start_date": self.t0.isoformat(), "due_date": self._d(10), "priority": "High"}
        self.login(self.PCM)
        self.assertEqual(self.client.post(f"{self.base}/tasks/", body, format="json").status_code, 403)          # PCM no longer creates tasks
        self.login(self.ENG)
        self.assertEqual(self.client.post(f"{self.base}/tasks/", body, format="json").status_code, 403)          # another department
        self.login(self.PO)
        self.assertTrue(self.client.get(f"{self.base}/constraints/{c.id}/").data["can_add_task"])
        self.assertEqual(self.client.post(f"{self.base}/tasks/", {**body, "due_date": self._d(25)}, format="json").status_code, 400)   # after the action date
        eng = self._u(self.ENG)
        self.assertEqual(self.client.post(f"{self.base}/tasks/", {**body, "assignee": eng.id}, format="json").status_code, 400)         # not of the department
        r = self.client.post(f"{self.base}/tasks/", {**body, "description": "Expedite the supplier and confirm delivery"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        tid = r.data["id"]
        self.assertEqual((r.data["department"], r.data["status"], r.data["progress"]), ("Procurement", "open", 0))
        self.assertTrue(Notification.objects.filter(user=self._u(self.PCM), title__contains="assigned to IMR Procurement Officer", cc=True).exists())   # PCM in CC
        r = self.client.post(f"{self.base}/tasks/{tid}/progress/", {"progress": 60, "note": "PO issued, supplier confirmed shipment"}, format="json")
        self.assertEqual((r.status_code, r.data["status"], r.data["progress"]), (200, "in_progress", 60))
        self.assertEqual(self.client.post(f"{self.base}/tasks/{tid}/progress/", {"progress": 100}, format="json").status_code, 400)   # evidence needed
        held = c.lines.filter(status="open").count()
        r = self.client.post(f"{self.base}/tasks/{tid}/progress/", {"progress": 100, "note": "Delivered — DN-881", "completed_date": self.t0.isoformat()}, format="json")
        self.assertEqual((r.status_code, r.data["status"], r.data["closure_requested"], r.data["awaiting_pcm"]), (200, "completed", True, True))
        c.refresh_from_db()
        self.assertEqual(c.status, "open")                                                                           # not closed yet
        pcm = self._u(self.PCM)
        self.assertTrue(Notification.objects.filter(user=pcm, title__contains="closure request, tasks completed").exists())
        self.login(self.PCM)
        inbox = self.client.get("/api/inbox/").data["requests"]
        self.assertTrue(any(x["id"] == c.id and x["kind"] == "tasks" for x in inbox))
        r = self.client.post(f"{self.base}/constraints/{c.id}/decide/", {"decision": "confirmed", "note": "Checked DN-881"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        c.refresh_from_db()
        self.assertEqual((c.status, c.actual_date), ("closed", self.t0))
        self.assertIn("DN-881", c.evidence)
        self.assertEqual(c.lines.filter(closed_how="constraint", closed_on=self.t0).count(), held)
        self.assertTrue(Notification.objects.filter(user=po, title__contains="closure confirmed").exists())
        d = self.client.get(f"{self.base}/tasks/{tid}/").data
        self.assertEqual((d["closure"]["decision"], d["awaiting_pcm"]), ("confirmed", False))

    def test_subtasks_roll_up_and_the_pcm_returns_the_closure(self):
        c = self._c()
        po, eng = self._u(self.PO), self._u(self.ENG)
        self.login(self.PO)
        t = self.client.post(f"{self.base}/tasks/", {"constraint": c.id, "assignee": po.id, "due_date": self._d(12)}, format="json").data
        url = f"{self.base}/tasks/{t['id']}"
        self.assertEqual(self.client.post(f"{url}/subtasks/", {"title": "x", "assignee": eng.id, "due_date": self._d(13)}, format="json").status_code, 400)  # after the task
        a = self.client.post(f"{url}/subtasks/", {"title": "Confirm the PO with the supplier", "assignee": po.id, "due_date": self._d(4), "weight": 1}, format="json")
        self.assertEqual(a.status_code, 200, a.content)
        r = self.client.post(f"{url}/subtasks/", {"title": "Approve the material submittal", "assignee": eng.id, "due_date": self._d(8), "weight": 3}, format="json").data
        s1, s2 = r["subtasks"][0], r["subtasks"][1]
        self.assertEqual((s1["number"], s2["number"]), (f"{t['number']}.1", f"{t['number']}.2"))
        self.assertEqual(self.client.post(f"{url}/progress/", {"progress": 50, "note": "x"}, format="json").status_code, 400)        # from the subtasks
        self.assertEqual(self.client.post(f"{url}/progress/", {"progress": 100, "note": "x"}, format="json").status_code, 400)       # subtasks open
        # the subtask's assignee (another department) updates it
        self.login(self.ENG)
        self.assertTrue(any(x["kind"] == "subtask" for x in self.client.get("/api/inbox/").data["my_tasks"]))
        self.assertEqual(self.client.post(f"{url}/subtasks/{s1['id']}/", {"progress": 50, "note": "x"}, format="json").status_code, 403)   # not his
        d = self.client.post(f"{url}/subtasks/{s2['id']}/", {"progress": 100, "note": "Submittal MS-PRO-014 approved", "completed_date": self.t0.isoformat()}, format="json").data
        self.assertEqual(d["progress"], 75)                                                                           # 3 / 4 of the weight
        self.login(self.PO)
        d = self.client.post(f"{url}/subtasks/{s1['id']}/", {"progress": 100, "note": "PO 4410 confirmed", "completed_date": self.t0.isoformat()}, format="json").data
        self.assertEqual((d["progress"], d["subtasks_open"], d["status"]), (100, 0, "in_progress"))
        r = self.client.post(f"{url}/progress/", {"progress": 100, "note": "Delivered and inspected", "completed_date": self.t0.isoformat()}, format="json")
        self.assertTrue(r.data["closure_requested"])
        self.login(self.PCM)
        self.assertEqual(self.client.post(f"{self.base}/constraints/{c.id}/decide/", {"decision": "returned"}, format="json").status_code, 400)   # note needed
        r = self.client.post(f"{self.base}/constraints/{c.id}/decide/", {"decision": "returned", "note": "Attach the inspection report"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        c.refresh_from_db()
        self.assertEqual(c.status, "open")
        d = self.client.get(f"{url}/").data
        self.assertEqual((d["status"], d["closure"]["decision"]), ("in_progress", "returned"))
        # completed again → a new request
        self.login(self.PO)
        r = self.client.post(f"{url}/progress/", {"progress": 100, "note": "Inspection report QC-312 attached", "completed_date": self.t0.isoformat()}, format="json")
        self.assertEqual((r.status_code, r.data["closure_requested"]), (200, True))

    def test_several_tasks_bulk_cancel_and_permissions(self):
        c = self._c()
        po = self._u(self.PO)
        self.login(self.PO)
        a = self.client.post(f"{self.base}/tasks/", {"constraint": c.id, "assignee": po.id, "title": "Issue PO", "due_date": self._d(5)}, format="json").data
        b = self.client.post(f"{self.base}/tasks/", {"constraint": c.id, "assignee": po.id, "title": "Inspect material on arrival"}, format="json").data
        self.assertEqual(str(b["due_date"]), c.required_by.isoformat())                                                   # ends on the action date
        r = self.client.post(f"{self.base}/tasks/{b['id']}/progress/", {"progress": 100, "note": "Inspected"}, format="json")
        self.assertEqual((r.status_code, r.data["closure_requested"]), (200, False))                                   # another task still open
        r = self.client.post(f"{self.base}/tasks/{a['id']}/progress/", {"progress": 100, "note": "PO 4410 issued"}, format="json")
        self.assertTrue(r.data["closure_requested"])
        # bulk: one task per open constraint of the department with a future action date
        tech = self._c("Technical")
        self.login(self.ENG)
        r = self.client.post(f"{self.base}/tasks/", {"all_open": True, "filters": {"owner_party": "Technical"}}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertGreater(r.data["created"], 0)
        self.assertEqual(self.client.post(f"{self.base}/tasks/", {"all_open": True}, format="json").data["created"], 0)
        t = next(x for x in r.data["tasks"] if x["constraint"]["id"] == tech.id)
        self.assertEqual(self.client.patch(f"{self.base}/tasks/{t['id']}/", {"due_date": self._d(2), "start_date": self._d(3)}, format="json").status_code, 400)
        lst = self.client.get(f"{self.base}/tasks/", {"status": "active", "department": "Technical"}).data
        self.assertEqual((lst["can_create"], lst["my_department"]), (True, "Technical"))
        self.login(self.PCM)
        self.assertEqual(self.client.post(f"{self.base}/constraints/{tech.id}/close/", {"evidence": "Cleared on site"}, format="json").status_code, 400)
        svc.close_constraint(tech, "Cleared on site", self.t0, self._u(self.PCM), "PCM")      # closed another way (e.g. No Issue)
        self.assertEqual(self.client.get(f"{self.base}/tasks/{t['id']}/").data["status"], "cancelled")
        self.login("planner.imr@aicc.example")
        self.assertEqual(self.client.get(f"{self.base}/tasks/").status_code, 200)
        self.assertEqual(self.client.post(f"{self.base}/tasks/{a['id']}/cancel/", {"note": "x"}, format="json").status_code, 403)

    def test_every_responsible_department_runs_the_cycle(self):
        """6.17.4: each department with open constraints has a person who creates, completes and requests the closure; the
        PCM confirms and the constraint's activities and amount are released."""
        from django.db.models import Count, Q
        from apps.core.models import Notification
        from apps.core.services import department_team
        depts = sorted(set(self.imr.constraints.filter(status="open").exclude(owner_party__in=("", "Not assigned", "Multiple parties"))
                           .values_list("owner_party", flat=True)))
        self.assertGreaterEqual(len(depts), 5)
        pcm = self._u(self.PCM)
        for d in depts:
            person = department_team(self.imr, d).order_by("id").first()
            self.assertIsNotNone(person, f"nobody of {d} on IMR")
            c = (self.imr.constraints.filter(status="open", owner_party=d).annotate(n=Count("lines", filter=Q(lines__status="open")))
                 .order_by("-n").first())
            c.required_by, c.required_manual, c.required_source = self.t0 + dt.timedelta(days=15), True, "manual"
            c.save()
            held = c.lines.filter(status="open").count()
            self.login(person.email)
            r = self.client.post(f"{self.base}/tasks/", {"constraint": c.id, "assignee": person.id, "due_date": self._d(10)}, format="json")
            self.assertEqual(r.status_code, 201, (d, r.content))
            r = self.client.post(f"{self.base}/tasks/{r.data['id']}/progress/", {"progress": 100, "note": f"{d} work done", "completed_date": self.t0.isoformat()},
                                 format="json")
            self.assertTrue(r.data["closure_requested"], d)
            self.login(self.PCM)
            self.assertEqual(self.client.post(f"{self.base}/constraints/{c.id}/decide/", {"decision": "confirmed"}, format="json").status_code, 200, d)
            c.refresh_from_db()
            self.assertEqual((c.status, c.actual_date, float(c.v4w or 0), float(c.v4m or 0)), ("closed", self.t0, 0.0, 0.0), d)
            self.assertEqual(c.lines.filter(status="closed", closed_how="constraint").count() >= held, True, d)
            self.assertTrue(Notification.objects.filter(user=person, title__contains=f"{c.number} closed").exists(), d)
        self.assertTrue(Notification.objects.filter(cc=True, user=pcm, title__contains="revenue released").exists())

    def test_task_reminders(self):
        from apps.controls import tasks as T
        from apps.core.models import Notification
        c = self._c()
        po = self._u(self.PO)
        self.login(self.PO)
        t = self.client.post(f"{self.base}/tasks/", {"constraint": c.id, "assignee": po.id, "due_date": self._d(1)}, format="json").data
        self.assertEqual(T.reminders(), 1)
        self.assertEqual(T.reminders(), 0)
        self.assertTrue(Notification.objects.filter(user=po, title__contains=f"task {t['number']} due tomorrow").exists())
        self.assertEqual(T.reminders(self.t0 + dt.timedelta(days=3)), 1)        # overdue notice


@needs_files
class GuidedJourneyTests(APITestCase):
    """6.19: Guided journeys on live data, the action-date period filter (this month / this quarter) and quarterly performance."""
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        self.imr = Project.objects.get(code="IMR")
        self.base = f"/api/projects/{self.imr.pk}/controls"
        r = self.client.post("/api/auth/login/", {"email": "project.controls.manager.imr@aicc.example", "password": "IPCM@2026"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + r.data["access"])

    def test_both_journeys_follow_the_demonstration_cycles(self):
        r = self.client.get(f"{self.base}/journeys/")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertLess(r.data["constraint"]["current"], 8)
        self.assertEqual(r.data["no_issue"]["summary"]["request"], None)
        out = io.StringIO()
        call_command("demo_journeys", project="IMR", stdout=out)
        self.assertIn("closure confirmed", out.getvalue())
        self.assertIn("classified as a Controllable constraint", out.getvalue())
        r = self.client.get(f"{self.base}/journeys/")
        a = r.data["constraint"]
        self.assertEqual(a["current"], 8)                                   # every step done
        self.assertEqual(a["closure"]["decision"], "confirmed")
        self.assertEqual([x["progress"] for x in a["tasks"][0]["subtasks"]], [100, 100])     # the animated journey's subtask bars
        self.assertEqual(a["constraint"]["status"], "closed")
        self.assertEqual(a["constraint"]["lines_open"], 0)
        self.assertGreater(a["now"]["released_lines"], 0)
        b = r.data["no_issue"]
        self.assertEqual(b["summary"]["request"]["status"], "confirmed")
        self.assertEqual((b["classified_n"], b["returned_n"]), (1, 1))
        self.assertEqual({x["key"] for x in b["examples"]} >= {"classified", "returned", "confirmed"}, True)
        self.assertEqual(b["example"]["status"], "Controlled")
        self.assertEqual(b["example"]["constraint"]["owner_party"], "Procurement")
        again = io.StringIO()
        call_command("demo_journeys", project="IMR", stdout=again)      # runs once per project
        self.assertEqual(again.getvalue().count("skipped"), 2)

    def test_action_date_this_month_and_this_quarter(self):
        from .services import current_bounds
        m0, m1 = current_bounds("month")
        q0, q1 = current_bounds("quarter")
        self.assertEqual((m0.day, q0.month % 3), (1, 1))
        c = self.imr.constraints.filter(status="open").exclude(owner_party="").first()
        c.required_by = m1
        c.save()
        r = self.client.get(f"{self.base}/management/", {"due": "month"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual([k["constraint"] for k in r.data["constraints"]], [c.pk])
        self.assertEqual(r.data["totals"]["due_month"], 1)
        r = self.client.get(f"{self.base}/management/", {"due": "quarter"})
        self.assertIn(c.pk, [k["constraint"] for k in r.data["constraints"]])
        self.assertGreaterEqual(r.data["totals"]["due_quarter"], 1)
        self.assertEqual(r.data["totals"]["due_quarter_from"], q0.isoformat())

    def test_quarterly_clearance_performance(self):
        r = self.client.get(f"{self.base}/performance/", {"period": "quarter"})
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.data["period"], "quarter")
        self.assertEqual(len(r.data["periods"]), 4)
        self.assertRegex(r.data["periods"][-1]["label"], r"^Q[1-4] \d{4}$")
