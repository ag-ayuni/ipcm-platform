"""Planning: master schedule as baseline, weekly 4-week and monthly 4-month look-ahead versions, comparison, critical path
from the master schedule “Critical” column, and action dates for the ticked constraints."""
import os as _os
_os.environ.setdefault("DEMO_PASSWORD", "IPCM@2026")   # test accounts only

import io

from django.core.management import call_command
from openpyxl import Workbook, load_workbook
from rest_framework.test import APITestCase

from apps.core.models import Project, SystemSetting
from apps.lookahead import services as svc
from apps.lookahead.models import Activity, PlanVersion

import os
import unittest
from pathlib import Path

# The repository ships without Excel files. Tests that need Al-Ayuni's five IMR files run only when
# IPCM_INITIAL_DATA points at a folder holding them; the rest always run.
DATA = Path(os.getenv("IPCM_INITIAL_DATA") or os.getenv("UFUQ_INITIAL_DATA") or "/nonexistent")   # UFUQ_… = name before v5.1
needs_files = unittest.skipUnless((DATA / "Imam_Muslim_Master_Schedule.xlsx").exists(), "set IPCM_INITIAL_DATA to the folder with the IMR Excel files")


def relax_import_checks():
    from apps.accounts import roles as _R
    _R.invalidate()
    """Tests that are about other rules import files without Remarks / Action Date and without a data date."""
    s = SystemSetting.get()
    s.la_require_remarks_action_date = s.la_4m_data_date_check = False
    s.save()


def sheet(rows, header, title="4 Weeks Look Ahead"):
    """A workbook laid out like Al-Ayuni's files: first column empty, header on row 2."""
    wb = Workbook()
    ws = wb.active
    ws.title = title
    ws.append([None])
    ws.append([None, *header])
    for r in rows:
        ws.append([None, *r])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    buf.name = "test.xlsx"
    return buf


LA_HEAD = ["Activity ID", "Activity Name", "Budgeted Total Cost", "Start", "Finish", "Critical", "Activity Status", "Readiness Status",
           "Subcontractor (Procurement)", "Material (Procurement)", "Design & Information (Engineering)",
           "Permits & Regulatory (Interface)", "Site, Space & Access (PM)", "Manpower (PM)", "Plant & Equipment (PM)", "HSE", "Quality",
           "Contractual & Commercial", "Remarks", "Action Date"]


@needs_files
class PlanningFlows(APITestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        self.imr = Project.objects.get(code="IMR")
        self.base = f"/api/projects/{self.imr.pk}"
        relax_import_checks()

    def login(self, email):
        r = self.client.post("/api/auth/login/", {"email": email, "password": "IPCM@2026"}, format="json")
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + r.data["access"])

    def test_initial_load_master_is_baseline_and_versions_exist(self):
        acts = self.imr.activities
        self.assertEqual(acts.filter(in_master=True).count(), 9589)
        self.assertEqual(acts.filter(activity_status="Completed").count(), 876)
        self.assertEqual(acts.filter(in_4w=True).count(), 457)
        self.assertEqual(acts.filter(in_4m=True).count(), 1265)
        ms = PlanVersion.objects.get(project=self.imr, kind="ms")
        self.assertTrue(ms.is_baseline)
        self.assertEqual(str(ms.data_date), "2026-08-01")
        w = PlanVersion.objects.get(project=self.imr, kind="4w")
        self.assertEqual(str(w.period), "2026-08-01")       # Saturday of the data date
        m = PlanVersion.objects.get(project=self.imr, kind="4m")
        self.assertEqual(str(m.period), "2026-08-01")       # first day of the month
        a = acts.get(activity_id="MS-1000")                  # “20-Oct-2025 A” → actual start
        self.assertTrue(a.start_actual)
        self.assertEqual(a.bl_start, a.start)
        # readiness: the 4-week plan governs over the 4-month plan on the same data date
        x = acts.get(activity_id="SD-SB-2370")               # 4M: Uncontrolled · 4W: No Issue
        self.assertEqual(x.status, "No Issue")
        self.assertEqual(x.readiness_version.kind, "4w")
        y = acts.get(activity_id="SD-SA-2370")
        self.assertEqual(y.checked(), ["sub", "permits", "site", "commercial"])   # 4W row: four columns ticked
        self.assertTrue(y.c_sub and not y.c_mat)
        # Financial: the new constraint, ticked on 7 activities of the current plans, party Finance
        self.assertEqual(acts.filter(c_fin=True).count(), 7)
        self.assertTrue(acts.get(activity_id="PR-BI-10120").c_fin)
        self.assertEqual(svc.party_of(["fin"]), "Finance")

    def test_critical_from_the_master_critical_column(self):
        acts = self.imr.activities
        self.assertEqual(SystemSetting.get().critical_limit, 2)          # critical = total float ≤ 2 days
        self.assertEqual(acts.filter(critical=True).count(), acts.filter(critical_value__lte=2).count())
        self.assertEqual(acts.filter(critical=True).count(), 848)
        self.assertFalse(acts.get(activity_id="MS-1000").critical)    # Critical = 91
        self.assertTrue(acts.get(activity_id="MS-1190").critical)     # Critical = −7
        self.login("project.controls.manager.imr@aicc.example")
        d = self.client.get(self.base + "/critical-path/").data
        self.assertEqual(d["counts"]["critical"], 848)
        self.assertEqual(d["limit"], 2)
        self.assertTrue(all(x["critical_value"] <= 2 for x in d["path"]))
        starts = [x["start"] for x in d["path"] if x["start"]]
        self.assertEqual(starts, sorted(starts))
        # work category (Major WBS) and work package (Sub-WBS) from the files; “ENGINEERING” / “Engineering” are one category
        cats = {c["name"]: c for c in d["categories"]}
        self.assertEqual((cats["CONSTRUCTION"]["critical"], cats["ENGINEERING"]["critical"], cats["PROCUREMENT"]["critical"]), (814, 3, 0))
        self.assertEqual(cats["ENGINEERING"]["activities"], 381)                       # 366 + 15 (As built and close out)
        self.assertEqual(sum(c["critical"] for c in d["categories"]), d["counts"]["critical_open"])
        self.assertEqual({p["name"]: p["critical"] for p in cats["CONSTRUCTION"]["packages"]}["Infra"], 485)
        self.assertEqual(acts.get(activity_id="CN-NA-I4-UT-11540").wbs_sub, "Infra")
        # scope: the current 4-week / 4-month look-ahead with that plan's own Critical values
        self.assertEqual({k: v["critical_open"] for k, v in d["scopes"].items()}, {"all": 848, "4w": 4, "4m": 98})
        self.assertTrue(all("bl_start" in x and "bl_finish" in x for x in d["path"][:5]))       # for the Gantt baseline
        w = self.client.get(self.base + "/critical-path/?scope=4w").data
        self.assertEqual((w["scope"], w["counts"]["activities"], w["counts"]["critical_open"]), ("4w", 457, 4))
        self.assertTrue(w["version"]["label"].startswith("4-week look-ahead"))
        self.assertTrue(all(x["category"] == "CONSTRUCTION" and x["package"] == "Infra" for x in w["path"]))
        self.assertEqual(self.client.get(self.base + "/critical-path/?scope=4m").data["counts"]["critical_open"], 98)
        self.assertEqual(self.client.get("/api/projects/0/critical-path/?scope=4w").data["counts"]["critical_open"], 4)   # portfolio
        # Gantt roll-up of the master schedule: work category → work package, with the list's filters
        g = self.client.get(self.base + "/activities/gantt/").data
        self.assertEqual((g["total"]["n"], g["total"]["start"], g["total"]["finish"], len(g["groups"])), (9589, "2025-10-20", "2028-04-19", 7))
        con = next(x for x in g["groups"] if x["name"] == "CONSTRUCTION")
        self.assertEqual((con["n"], con["critical"], {p["name"]: p["n"] for p in con["packages"]}["Infra"]), (8544, 814, 4578))
        self.assertEqual(sum(x["n"] for x in con["packages"]), con["n"])
        self.assertEqual(self.client.get(self.base + "/activities/gantt/", {"critical": "1"}).data["total"]["n"], 848)
        self.assertEqual(self.client.get(self.base + "/activities/", {"master": 1, "wbs_major": "CONSTRUCTION", "wbs_sub": "Infra", "ordering": "start"}).data["count"], 4578)
        # filters on the master schedule
        self.assertEqual(self.client.get(self.base + "/activities/", {"master": 1, "wbs_major": "engineering"}).data["count"], 381)
        self.assertEqual(self.client.get(self.base + "/activities/", {"master": 1, "wbs_sub": "Infra"}).data["count"], 4578)
        # the administrator moves the critical limit: activities are re-flagged
        self.login("system.administrator@aicc.example")
        self.assertEqual(self.client.put("/api/settings/", {"critical_limit": 5}, format="json").status_code, 200)
        self.assertEqual(acts.filter(critical=True).count(), acts.filter(critical_value__lte=5).count())
        self.assertNotIn("work_types", self.client.get("/api/settings/").data)       # v4.3: no work-type configuration
        s = SystemSetting.get()
        s.critical_limit = 2
        s.save()

    def test_weekly_versions_revisions_and_comparison(self):
        self.login("project.controls.manager.imr@aicc.example")
        w1 = PlanVersion.objects.get(project=self.imr, kind="4w")
        rows = [["SD-SA-2370", "Shopdrawing Approval-Dry Utilities-Existing Electrical Utility Layout", 0, "2025-10-20", "2026-08-19", 3, "In Progress", "Uncontrolled",
                 False, False, False, False, False, False, False, False, False, True, "Commercial issue", None],
                ["NEW-0001", "Activity not in the master", 100, "2026-08-10", "2026-08-12", 40, "Not Started", "Controlled",
                 False, False, True, False, False, False, False, False, False, False, None, None],
                ["DQ-0001", "No Issue but a column ticked", 0, "2026-08-11", "2026-08-12", 30, "Not Started", "No Issue",
                 False, True, False, False, False, False, False, False, False, False, None, None]]
        r = self.client.post(self.base + "/imports/", {"file": sheet(rows, LA_HEAD), "kind": "4w", "period": "2026-08-10", "preview": "1"}, format="multipart")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.data["period"], "2026-08-08")      # the week starts on Saturday
        self.assertEqual(r.data["not_in_master"], ["DQ-0001", "NEW-0001"])
        self.assertEqual(r.data["data_issues"], 1)                 # No Issue with a ticked column is flagged
        r = self.client.post(self.base + "/imports/", {"file": sheet(rows, LA_HEAD), "kind": "4w", "period": "2026-08-08"}, format="multipart")
        self.assertEqual(r.status_code, 200, r.content)
        w2 = PlanVersion.objects.get(project=self.imr, kind="4w", period="2026-08-08")
        a = Activity.objects.get(project=self.imr, activity_id="SD-SA-2370")
        self.assertEqual(a.status, "Uncontrolled")              # the newer week governs
        self.assertEqual(a.checked(), ["commercial"])
        self.assertEqual(a.readiness_version_id, w2.pk)
        self.assertTrue(Activity.objects.get(project=self.imr, activity_id="NEW-0001").in_4w)
        self.assertFalse(Activity.objects.get(project=self.imr, activity_id="SD-SB-2370").in_4w)   # not in the new week
        self.assertFalse(Activity.objects.get(project=self.imr, activity_id="NEW-0001").in_master)
        # the earlier week stays for reference
        self.assertEqual(self.client.get(f"{self.base}/versions/{w1.pk}/").data["count"], 457)
        c = self.client.get(f"{self.base}/versions/compare/?a={w1.pk}&b={w2.pk}").data
        self.assertIn("cu_remarks", c["a"])
        self.assertEqual(self.client.get(f"/api/reports/{self.imr.pk}/plan-compare.xlsx", {"a": w1.pk, "b": w2.pk}).status_code, 200)
        self.assertEqual(c["counts"]["added"], 2)
        self.assertEqual(c["counts"]["removed"], 456)
        dq = self.client.get(self.base + "/activities/?flag=issue").data
        self.assertEqual([x["activity_id"] for x in dq["results"]], ["DQ-0001"])
        self.assertTrue(dq["results"][0]["data_issue"])
        changed = next(x for x in c["rows"] if x["activity_id"] == "SD-SA-2370")
        self.assertIn("Readiness", [d["label"] for d in changed["diffs"]])
        # the same week imported again → revision 2, revision 1 superseded
        r = self.client.post(self.base + "/imports/", {"file": sheet(rows[:1], LA_HEAD), "kind": "4w", "period": "2026-08-08"}, format="multipart")
        self.assertEqual(r.data["revision"], 2)
        self.assertTrue(PlanVersion.objects.get(pk=w2.pk).superseded)
        # an older week imported afterwards does not override the newer week's readiness
        self.client.post(self.base + "/imports/", {"file": open(DATA / "4_Weeks_Look_Ahead.xlsx", "rb"), "kind": "4w", "period": "2026-08-01"}, format="multipart")
        a.refresh_from_db()
        self.assertEqual(a.status, "Uncontrolled")
        # a look-ahead file imported as the master schedule is refused
        self.login("project.director.imr@aicc.example")
        r = self.client.post(self.base + "/imports/", {"file": sheet(rows, LA_HEAD), "kind": "ms", "preview": "1"}, format="multipart")
        self.assertEqual(r.status_code, 400)

    def test_action_dates_for_ticked_columns(self):
        a = Activity.objects.filter(project=self.imr, in_4w=True, status="Controlled").exclude(activity_id="SD-SA-2370").first()
        self.login("project.controls.manager.imr@aicc.example")
        r = self.client.patch(f"{self.base}/activities/{a.pk}/", {"changes": {"c_commercial": True, "d_commercial": "2026-08-05", "c_sub": True}, "submit": True}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.login("project.director.imr@aicc.example")
        r = self.client.post(f"{self.base}/activities/{a.pk}/approve/")
        self.assertEqual({x["key"]: x["date"] for x in r.data["checked"]}["commercial"], "2026-08-05")
        self.assertEqual(r.data["due"], "2026-08-05")
        con = self.imr.constraints.get(lines__activity=a, column="commercial")      # one constraint per column (and its remarks)
        line = con.lines.get(activity=a)
        self.assertEqual((str(line.action_date), line.date_source, line.status), ("2026-08-05", "column", "open"))
        self.assertEqual([x["item"] for x in con.categories], ["Contractual & Commercial"])
        self.assertTrue(self.imr.constraints.filter(lines__activity=a, column="sub").exists())
        # No Issue while a column is ticked is refused in the forms
        r = self.client.post(f"{self.base}/activities/{a.pk}/pd-update/", {"changes": {"status": "No Issue"}, "note": "x"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("status", r.data["errors"])
        self.assertIn("Data validation issue", r.data["detail"])
        # unticking a column removes its action date
        r = self.client.post(f"{self.base}/activities/{a.pk}/pd-update/", {"changes": {"c_commercial": False}, "note": "Cleared"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertIsNone(r.data["d_commercial"])
        self.assertEqual([x["key"] for x in r.data["checked"]], ["sub"])

    def test_baseline_and_master_reimport(self):
        self.login("project.director.imr@aicc.example")
        rows = [["MS-1000", "Commencement Date / NTP", 0, "20-Oct-2025 A", None, 91, "Completed"],
                ["MS-1190", "Project Completion", 0, None, "2028-05-01", -3, "Not Started"]]
        head = ["Activity ID", "Activity Name", "Budgeted Total Cost", "Start", "Finish", "Critical", "Activity Status"]
        r = self.client.post(self.base + "/imports/", {"file": sheet(rows, head, "Master"), "kind": "ms", "period": "2026-09-01"}, format="multipart")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertFalse(r.data["baseline"])                 # a baseline already exists
        a = Activity.objects.get(project=self.imr, activity_id="MS-1190")
        self.assertEqual(str(a.finish), "2028-05-01")
        self.assertEqual(str(a.bl_finish), "2028-04-19")       # the baseline stays
        self.assertEqual(Activity.objects.filter(project=self.imr, missing=True).count(), 9587)
        v = PlanVersion.objects.get(project=self.imr, kind="ms", period="2026-09-01")
        self.login("project.controls.manager.imr@aicc.example")
        self.assertEqual(self.client.post(f"{self.base}/versions/{v.pk}/baseline/").status_code, 403)
        self.login("project.director.imr@aicc.example")
        self.assertEqual(self.client.post(f"{self.base}/versions/{v.pk}/baseline/").status_code, 200)
        a.refresh_from_db()
        self.assertEqual(str(a.bl_finish), "2028-05-01")

    def test_internal_and_external_schedules(self):
        """The client's (External) files are imported next to Al-Ayuni's (Internal) ones; the project setting decides what is shown."""
        self.login("project.controls.manager.imr@aicc.example")
        ms_head = ["Major Wbs", "Sub-Wbs", "Activity ID", "Activity Name", "Budgeted Total Cost", "Start", "Finish", "Critical", "Activity Status"]
        ms = [["CONSTRUCTION", "Infra", "SD-SA-2370", "Client copy of an internal activity", 1000, "2026-08-02", "2026-08-20", 0, "Not Started"],
              ["CONSTRUCTION", "Infra", "CL-0001", "Client-only activity", 500, "2026-08-03", "2026-08-30", 5, "Not Started"]]
        # the first External master is allowed for the PCM even though the internal master import is locked
        r = self.client.post(self.base + "/imports/", {"file": sheet(ms, ms_head, "Master"), "kind": "ms", "schedule": "ext"}, format="multipart")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["schedule"], "ext")
        la_rows = [["SD-SA-2370", "Client copy", 1000, "2026-08-02", "2026-08-20", 0, "Not Started", "Uncontrolled", True] + [False] * 9 + ["client remark", None],
                   ["CL-0001", "Client-only activity", 500, "2026-08-03", "2026-08-30", 5, "Not Started", "No Issue"] + [False] * 10 + ["", None]]
        r = self.client.post(self.base + "/imports/", {"file": sheet(la_rows, LA_HEAD), "kind": "4w", "schedule": "ext"}, format="multipart")
        self.assertEqual(r.status_code, 200, r.data)
        acts = self.imr.activities
        self.assertEqual((acts.filter(schedule="int").count(), acts.filter(schedule="ext").count()), (9589, 2))
        # the same Activity ID lives in both schedules, each with its own readiness
        i, e = acts.get(schedule="int", activity_id="SD-SA-2370"), acts.get(schedule="ext", activity_id="SD-SA-2370")
        self.assertEqual((i.status, e.status, e.remarks), ("Controlled", "Uncontrolled", ""))   # 6.6: the general Remarks are not read
        self.assertTrue(self.imr.constraints.filter(schedule="ext", lines__activity=e).exists())
        self.assertTrue(self.imr.constraints.filter(schedule="int", lines__activity=i).exists())
        # Internal and External (default)
        st = self.client.get(self.base + "/activities/stats/", {"master": 1}).data
        self.assertEqual((st["count"], st["by_schedule"]), (9591, {"int": 9589, "ext": 2}))
        s = self.client.get(self.base + "/summary/", {"horizon": "v4w"}).data
        self.assertEqual((s["activities"], s["by_schedule"]), (459, {"int": 457, "ext": 2}))
        self.assertEqual(len(s["currents"]), 2)
        self.assertEqual(self.client.get(self.base + "/activities/", {"window": "v4w", "schedule": "ext"}).data["count"], 2)
        cp = self.client.get(self.base + "/critical-path/?scope=4w").data
        self.assertEqual(cp["counts"]["critical_open"], 5)                                # 4 internal + 1 external
        # the administrator shows Internal only, then External only
        self.login("system.administrator@aicc.example")
        self.assertEqual(self.client.patch(self.base + "/", {"schedule_view": "nope"}, format="json").status_code, 400)
        for view, n4w, nms, crit in (("int", 457, 9589, 4), ("ext", 2, 2, 1)):
            self.assertEqual(self.client.patch(self.base + "/", {"schedule_view": view}, format="json").data["schedule_view"], view)
            self.assertEqual(self.client.get(self.base + "/summary/", {"horizon": "v4w"}).data["activities"], n4w)
            self.assertEqual(self.client.get(self.base + "/activities/stats/", {"master": 1}).data["count"], nms)
            self.assertEqual(self.client.get(self.base + "/critical-path/?scope=4w").data["counts"]["critical_open"], crit)
            self.assertEqual({v["schedule"] for v in self.client.get(self.base + "/versions/").data["results"]}, {view})
            cons = self.client.get(self.base + "/controls/constraints/", {"page_size": 500}).data["results"]
            self.assertFalse(any(c["schedule"] == ("ext" if view == "int" else "int") for c in cons))
            self.assertEqual(self.client.get("/api/projects/0/summary/", {"horizon": "v4w"}).data["activities"], n4w)   # portfolio follows
        self.client.patch(self.base + "/", {"schedule_view": "both"}, format="json")

    def test_templates_use_the_agreed_headers(self):
        self.login("project.controls.manager.imr@aicc.example")
        for kind, sheet_name, head in (("ms", "Master", "Critical"), ("4w", "4 Weeks Look Ahead", "Contractual & Commercial"),
                                       ("4m", "4 Months Look Ahead", "Readiness Status")):
            r = self.client.get(f"/api/templates/{kind}.xlsx")
            if kind in ("4w", "4m"):
                hdr = [c.value for c in load_workbook(io.BytesIO(r.content))[sheet_name][2]]
                self.assertEqual(hdr.count("Material (Procurement)"), 1)
                self.assertEqual(hdr[0:3], ["Major Wbs", "Sub-Wbs", "Activity ID"])   # the 6.0 layout starts in column A
                self.assertIn("Financial", hdr)
                i = hdr.index("Financial")
                self.assertEqual(hdr[i + 1:i + 3], ["Remarks for Financial", "Action date for Financial"])
                self.assertNotIn("Remarks", hdr)                                   # 6.6: no general Remarks / Action Date
                self.assertNotIn("Action Date", hdr)
            self.assertEqual(r.status_code, 200)
            wb = load_workbook(io.BytesIO(r.content))
            self.assertIn(sheet_name, wb.sheetnames)
            vals = [c.value for row in wb[sheet_name].iter_rows(max_row=2) for c in row]
            self.assertIn(head, vals)


@needs_files
class LookAheadImportChecks(APITestCase):
    """System settings → Look-ahead import checks (both on by default)."""
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        self.imr = Project.objects.get(code="IMR")
        self.base = f"/api/projects/{self.imr.pk}"
        r = self.client.post("/api/auth/login/", {"email": "project.controls.manager.imr@aicc.example", "password": "IPCM@2026"}, format="json")
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + r.data["access"])

    def post(self, rows, kind, **extra):
        """Rows in the NEW_HEAD layout (each constraint with its own remarks and action date)."""
        wb = Workbook()
        ws = wb.active
        ws.title = "4 Months Look Ahead" if kind == "4m" else "4 Weeks Look Ahead"
        ws.append([None])
        ws.append(NEW_HEAD)
        for x in rows:
            ws.append(x)
        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        buf.name = "test.xlsx"
        return self.client.post(self.base + "/imports/", {"file": buf, "kind": kind, **extra}, format="multipart")

    @staticmethod
    def row(aid, readiness, site=None, design=None, general=("", None)):
        """site / design = (remarks, action date) when that constraint is ticked; general = the file's Remarks / Action Date (ignored)."""
        out = ["Roads", "Civil", aid, aid, 10, "2026-09-10", "2026-09-30", 9, "Not Started", readiness]
        for c in (site, design):
            out += [True, c[0], c[1]] if c else [False, "", None]
        return out + list(general)

    def test_each_ticked_constraint_needs_its_own_remarks_and_action_date(self):
        """6.6: the check that stops the import reads each constraint's own columns — never the general Remarks / Action Date.
        It is off by default; switched on, a ticked constraint without its remarks or action date stops the import."""
        st = SystemSetting.get()
        self.assertFalse(st.la_require_remarks_action_date)
        rows = [self.row("R-1", "Controlled", site=("", "2026-08-05"), general=("General remark", "2026-08-05")),
                self.row("R-2", "Uncontrolled", site=("NOC pending", "2026-08-06"), design=("IFC pending", None)),
                self.row("R-3", "No Issue")]
        st.la_4m_data_date_check = False
        st.save()
        r = self.post(rows, "4w", period="2026-08-08", preview="1")
        self.assertEqual(r.status_code, 200, r.data)
        q = r.data["quality"]
        self.assertEqual(q["blocking"], [])                                                       # off: listed as warnings only
        warn = sorted((i["key"], i["field"]) for i in q["issues"] if "ticked without its own" in i["message"])
        self.assertEqual(warn, [("R-1", "r_site"), ("R-2", "d_design")])
        self.assertFalse(any(i["field"] in ("remarks", "action_date") for i in q["issues"]))      # the general columns are not checked
        st.la_require_remarks_action_date = True
        st.save()
        r = self.post(rows, "4w", period="2026-08-08", preview="1")
        self.assertTrue(any("needs its own remarks and action date" in b for b in r.data["quality"]["blocking"]), r.data["quality"]["blocking"])
        n = PlanVersion.objects.filter(project=self.imr, kind="4w").count()
        self.assertEqual(self.post(rows, "4w", period="2026-08-08").status_code, 400)            # nothing imported
        self.assertEqual(PlanVersion.objects.filter(project=self.imr, kind="4w").count(), n)
        rows[0] = self.row("R-1", "Controlled", site=("Shop drawing not approved", "2026-08-05"))
        rows[1] = self.row("R-2", "Uncontrolled", site=("NOC pending", "2026-08-06"), design=("IFC pending", "2026-08-07"))
        self.assertEqual(self.post(rows, "4w", period="2026-08-08").status_code, 200)

    def test_four_month_data_date_must_not_be_after_any_constraint_action_date(self):
        rows = [self.row("M-1", "Controlled", site=("Permit", "2026-08-20"), general=("", "2026-07-01")),   # general date ignored
                self.row("M-2", "Uncontrolled", design=("NOC", "2026-09-05"))]
        r = self.post(rows, "4m", preview="1")
        self.assertIn("Enter the data date of this 4-month look-ahead.", r.data["quality"]["blocking"])
        r = self.post(rows, "4m", preview="1", data_date="2026-09-01")
        bad = [(i["key"], i["field"]) for i in r.data["quality"]["issues"] if "before the data date" in i["message"]]
        self.assertEqual(bad, [("M-1", "d_site")])
        self.assertEqual(self.post(rows, "4m", data_date="2026-09-01").status_code, 400)
        r = self.post(rows, "4m", data_date="2026-08-20")                                       # equal to the earliest action date is allowed
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual((r.data["data_date"], r.data["period"], r.data["data_date_entered"]), ("2026-08-20", "2026-08-01", True))
        self.assertEqual(str(PlanVersion.objects.get(project=self.imr, kind="4m", period="2026-08-01", superseded=False).data_date), "2026-08-20")
        r = self.post([rows[0]], "4w", period="2026-08-08", preview="1")                         # the 4-week look-ahead has no data date
        self.assertFalse(any("data date" in b for b in r.data["quality"]["blocking"]))
        st = SystemSetting.get()
        st.la_4m_data_date_check = False
        st.save()
        self.assertEqual(self.post(rows, "4m", preview="1").data["quality"]["blocking"], [])


NEW_HEAD = ["Major Wbs", "Sub-Wbs", "Activity ID", "Activity Name", "Budgeted Total Cost", "Start", "Finish", "Critical", "Activity Status", "Readiness Status",
            "Site, Space & Access (PM)", "Remarks for Site, Space & Access (PM)", "Action date for Site, Space & Access (PM)",
            "Design & Information (Engineering)", "Remarks for Design & Information (Engineering)", "Action date for Design & Information (Engineering)",
            "Remarks", "Action Date"]


class NewLookAheadFormat(APITestCase):
    """6.0 file layout: header row 2 from column A, and per-constraint “Remarks for …” / “Action date for …” columns."""
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0, data="/nonexistent")   # projects and accounts only

    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        relax_import_checks()
        self.p = Project.objects.get(code="DGI")
        self.base = f"/api/projects/{self.p.pk}"
        r = self.client.post("/api/auth/login/", {"email": "project.director.dgi@aicc.example", "password": "IPCM@2026"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + r.data["access"])

    def book(self, rows):
        wb = Workbook()
        ws = wb.active
        ws.title = "4 Months Look Ahead"
        ws.append([None])
        ws.append(NEW_HEAD)
        for r in rows:
            ws.append(r)
        b = io.BytesIO()
        wb.save(b)
        b.seek(0)
        b.name = "4m.xlsx"
        return b

    def test_per_column_remarks_and_action_dates(self):
        rows = [["Roads", "Civil", "N-1", "Two constraints", 10, "2030-02-10", "2030-02-20", 3, "Not Started", "Uncontrolled",   # test-only rows
                 True, "Handover of plot 4", "2030-02-01", True, "IFC drawing pending", None, "Overall remark", "2030-02-01"],
                ["Roads", "Civil", "N-2", "No issue", 10, "2030-02-10", "2030-02-20", 3, "Not Started", "No Issue",
                 False, None, None, False, None, None, None, None]]
        r = self.client.post(self.base + "/imports/", {"file": self.book(rows), "kind": "4m", "preview": "1", "schedule": "int"}, format="multipart")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertNotIn("Remarks for Site, Space & Access (PM)", r.data["missing"])
        self.assertIn("Remarks for Site, Space & Access (PM)", r.data["mapped"])
        warn = [i for i in r.data["quality"]["issues"] if i["key"] == "N-1" and i["field"] == "d_design"]
        self.assertTrue(warn and warn[0]["level"] == "warning", r.data["quality"]["issues"])   # a warning, not a stop
        r = self.client.post(self.base + "/imports/", {"file": self.book(rows), "kind": "4m", "preview": "0", "schedule": "int"}, format="multipart")
        self.assertEqual(r.status_code, 200, r.data)
        a = Activity.objects.get(project=self.p, activity_id="N-1")
        self.assertEqual((a.r_site, str(a.d_site), a.r_design, a.d_design), ("Handover of plot 4", "2030-02-01", "IFC drawing pending", None))
        # not in a master schedule: critical from the look-ahead's own “Critical” (total float 3 > limit 2)
        self.assertEqual((a.critical_value, a.critical), (3, False))
        self.assertFalse(a.in_master)
        line = PlanVersion.objects.filter(project=self.p, kind="4m").latest("id").lines.get(activity_id="N-1")
        self.assertEqual(line.columns["site"], {"remarks": "Handover of plot 4", "date": "2030-02-01"})
        d = self.client.get(f"{self.base}/activities/{a.pk}/").data
        self.assertEqual({x["key"]: x["remarks"] for x in d["checked"]}, {"site": "Handover of plot 4", "design": "IFC drawing pending"})
        # one constraint per column; the activity is a line of each, carrying that constraint's own remarks
        self.assertEqual({(c.column, c.title) for c in self.p.constraints.filter(lines__activity=a)},
                         {("site", "Site, Space & Access (PM)"), ("design", "Design & Information (Engineering)")})
        from apps.controls.services import line_remarks
        from apps.controls.models import ConstraintLine
        self.assertEqual({l.constraint.column: line_remarks(l) for l in ConstraintLine.objects.filter(activity=a).select_related("constraint", "activity")},
                         {"site": "Handover of plot 4", "design": "IFC drawing pending"})
        # unticking a column clears its remarks and action date
        r = self.client.post(f"{self.base}/activities/{a.pk}/pd-update/", {"changes": {"c_site": False}, "note": "Cleared"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        a.refresh_from_db()
        self.assertEqual((a.r_site, a.d_site), ("", None))
        site = self.p.constraints.get(column="site", schedule=a.schedule, source="register")
        self.assertEqual((site.status, site.lines.get().closed_how), ("closed", "source"))   # its only activity is cleared → closed
        v = PlanVersion.objects.filter(project=self.p, kind="4m").latest("id")
        x = self.client.get(f"/api/reports/{self.p.pk}/summary.xlsx", {"horizon": "v4m", "version": v.pk})
        self.assertEqual(x.status_code, 200)
        ws = load_workbook(io.BytesIO(x.content))["Activities"]
        rows = [[c.value for c in r] for r in ws.iter_rows()]
        h = next(r for r in rows if "Activity ID" in r)
        n1 = next(r for r in rows if "N-1" in r)
        self.assertEqual(n1[h.index("Remarks for Site, Space & Access (PM)")], "Handover of plot 4")


    def test_actual_vs_planned_between_two_files(self):
        """v6.5: what the earlier 4-month file planned up to the next file's data date, against what the next file reports."""
        def row(aid, start, finish, status, ready="No Issue", budget=100):
            return ["Roads", "Civil", aid, aid, budget, start, finish, 5, status, ready, False, None, None, False, None, None, None, None]
        first = [row("P-1", "2030-01-05", "2030-01-20", "Not Started"),                          # planned start + finish in period → started and finished
                 row("P-2", "2030-01-10", "2030-03-01", "Not Started", "Uncontrolled", 300),     # planned start → still not started (slips)
                 row("P-3", "2030-01-12", "2030-03-01", "Not Started"),                          # planned start → no longer listed
                 row("P-4", "2030-02-10", "2030-03-01", "Not Started"),                          # planned after the period → started early
                 row("P-5", "2029-12-01", "2030-01-25", "In Progress")]                          # already started; planned finish → not finished
        second = [row("P-1", "2030-01-05", "2030-01-20", "Completed"),
                  row("P-2", "2030-02-04", "2030-03-20", "Not Started", "Uncontrolled", 300),
                  row("P-4", "2030-01-30", "2030-03-01", "In Progress"),
                  row("P-5", "2029-12-01", "2030-02-03", "In Progress")]
        for rows, period, dd in ((first, "2030-01-01", "2030-01-01"), (second, "2030-02-01", "2030-02-01")):
            r = self.client.post(self.base + "/imports/", {"file": self.book(rows), "kind": "4m", "preview": "0", "schedule": "int", "period": period, "data_date": dd},
                                 format="multipart")
            self.assertEqual(r.status_code, 200, r.data)
        a, b = PlanVersion.objects.filter(project=self.p, kind="4m").order_by("period")
        d = self.client.get(self.base + "/versions/compare/", {"a": a.pk, "b": b.pk}).data["pva"]
        self.assertEqual((d["period_from"], d["period_to"], d["days"]), ("2030-01-01", "2030-02-01", 31))
        st, fi = d["start"], d["finish"]
        self.assertEqual((st["planned"], st["done"], st["not_done"], st["not_listed"], st["rate"]), (3, 1, 1, 1, 50.0))
        self.assertEqual((st["planned_value"], st["done_value"], st["value_rate"]), (500.0, 100.0, 25.0))
        self.assertEqual((fi["planned"], fi["done"], fi["not_done"]), (2, 1, 1))              # P-1 finished, P-5 not
        self.assertEqual(d["ahead"], 1)                                                     # P-4
        late = {(x["activity_id"], x["what"]): x for x in d["late"]}
        self.assertEqual(late[("P-2", "start")]["slip"], 25)
        self.assertEqual(late[("P-2", "start")]["readiness"], "Uncontrolled")
        self.assertEqual(late[("P-5", "finish")]["slip"], 9)
        ready = {x["readiness"]: x for x in d["by_readiness"]}
        self.assertEqual((ready["No Issue"]["planned"], ready["No Issue"]["done"]), (2, 1))
        self.assertEqual(ready["Uncontrolled"]["rate"], 0.0)
        # reversed order: no actual vs planned
        self.assertIsNone(self.client.get(self.base + "/versions/compare/", {"a": b.pk, "b": a.pk}).data["pva"])
        # the 4-month summary shows the latest pair
        s = self.client.get(self.base + "/summary/", {"horizon": "v4m"}).data["plan_vs_actual"]
        self.assertEqual(s["start"]["done"], 1)
        # and the comparison workbook carries it
        r = self.client.get(f"/api/reports/{self.p.pk}/plan-compare.xlsx", {"a": a.pk, "b": b.pk})
        self.assertEqual(r.status_code, 200)
        from openpyxl import load_workbook
        wb = load_workbook(io.BytesIO(b"".join(r.streaming_content) if hasattr(r, "streaming_content") else r.content))
        self.assertIn("Actual vs planned", wb.sheetnames)
        self.assertEqual(wb["Not achieved"].max_row, 3)                                     # header + P-2 start + P-5 finish


class InitialProject(APITestCase):
    """The first project (DGI) is shipped in backend/initial_data in the 6.0 layout."""
    def test_shipped_file_parses_with_every_column(self):
        from pathlib import Path
        from openpyxl import load_workbook
        from apps.lookahead.services import parse_plan
        f = Path(__file__).resolve().parents[2] / "initial_data" / "4_Months_Look_Ahead-DG_Infra.xlsx"
        p = parse_plan(load_workbook(f, data_only=True), "4m")
        self.assertEqual(p["sheet"], "4 Months Look Ahead")
        self.assertEqual(p["missing"], [])
        rows = [r for r in p["rows"] if r.get("status") in ("Controlled", "Uncontrolled")]
        self.assertTrue(rows)
        self.assertFalse(any("remarks" in r or "action_date" in r for r in rows))            # 6.6: the general columns are not read
        self.assertTrue(any(r.get("r_site") for r in rows) and any(r.get("d_site") for r in rows))

    def test_shipped_ssrr_and_gte_and_the_sheet_choice(self):
        from pathlib import Path
        from openpyxl import load_workbook
        from apps.lookahead.services import parse_plan
        d = Path(__file__).resolve().parents[2] / "initial_data"
        s = parse_plan(load_workbook(d / "4_Months_Look_Ahead-SSRR.xlsx", data_only=True), "4m")
        self.assertEqual((s["sheet"], len(s["rows"]), s["missing"]), ("4 Months Look Ahead", 454, []))
        wb = load_workbook(d / "4_Months_Look_Ahead-GTE.xlsx", data_only=True)
        g = parse_plan(wb, "4m", "4 Months Look Ahead - GTE")                       # the sheet chosen
        self.assertEqual((g["sheet"], len(g["rows"])), ("4 Months Look Ahead - GTE", 1225))
        self.assertTrue(all(r["activity_id"].startswith("GTE") for r in g["rows"]))
        self.assertEqual(sorted(x["sheet"] for x in g["candidates"]), ["4 Months Look Ahead", "4 Months Look Ahead - GTE"])   # both offered
