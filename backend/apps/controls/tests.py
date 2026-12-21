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
        # releasing the last open activity closes the constraint by itself
        r = self.client.post(f"{url}/close_line/", {"lines": [l.id for l in ls[1:]], "evidence": "Delivery note DN-2"}, format="json")
        c.refresh_from_db()
        self.assertEqual((c.status, c.actual_date, svc.c_dict(c)["stage"]), ("closed", timezone.localdate(), "done"))
        self.assertTrue(c.events.filter(action="Closed — last activity cleared").exists())
        # reopen (reason required): the activities released by a person come back
        self.assertEqual(self.client.post(f"{url}/reopen/", {}, format="json").status_code, 400)
        r = self.client.post(f"{url}/reopen/", {"note": "Partial delivery only"}, format="json")
        self.assertEqual(r.data["status"], "open")
        self.assertEqual(c.lines.filter(status="open").count(), len(ls))
        # close the whole constraint at once — every activity released
        r = self.client.post(f"{url}/close/", {"evidence": "All delivered"}, format="json")
        self.assertEqual(r.data["status"], "closed")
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
        r2 = self.client.post(f"{self.base}/constraints/", {"title": "x", "owner_party": "PM", "activities": [a.id]}, format="json")
        self.assertEqual(r2.status_code, 400)
        self.assertIn("category", r2.data["errors"])
        # one activity can be unlinked, the last one cannot
        self.assertEqual(self.client.post(f"{self.base}/constraints/{cid}/link/", {"remove": [b.id]}, format="json").status_code, 200)
        self.assertEqual(self.client.post(f"{self.base}/constraints/{cid}/link/", {"remove": [a.id]}, format="json").status_code, 400)
        # the retired actions are gone; only the PD or PCM closes
        for act in ("cancel", "start", "resolve", "verify", "reject"):
            self.assertEqual(self.client.post(f"{self.base}/constraints/{cid}/{act}/", {"note": "x", "evidence": "x"}, format="json").status_code, 400, act)
        self.assertEqual(self.client.post(f"{self.base}/constraints/{cid}/close/", {"evidence": "DN-118"}, format="json").status_code, 403)
        self.login("project.controls.manager.imr@aicc.example")
        self.assertEqual(self.client.post(f"{self.base}/constraints/{cid}/close/", {}, format="json").status_code, 400)   # evidence required
        r = self.client.post(f"{self.base}/constraints/{cid}/escalate/", {"level": 2, "note": "Supplier needs HQ push"}, format="json")
        self.assertEqual(r.data["escalation"], 2)
        r = self.client.post(f"{self.base}/constraints/{cid}/close/", {"evidence": "Delivery note DN-118"}, format="json")
        self.assertEqual((r.data["status"], r.data["status_label"]), ("closed", "Closed"))
        self.assertEqual(self.client.patch(f"{self.base}/constraints/{cid}/", {"priority": "Low"}, format="json").status_code, 400)   # reopen first
        # viewers cannot change; portfolio is read-only
        self.login("construction.manager.imr@aicc.example")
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
        svc.act(c, "close_line", {"line": l.id, "evidence": "DN-9"}, User.objects.get(email="project.director.imr@aicc.example"), "PD")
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
