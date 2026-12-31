"""End-to-end API tests for the main journeys. Run: python manage.py test"""
import os as _os
_os.environ.setdefault("DEMO_PASSWORD", "IPCM@2026")   # test accounts only


from django.core.management import call_command
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.core.models import Project

import os
import unittest
from pathlib import Path

# The repository ships without Excel files. Tests that need Al-Ayuni's five IMR files run only when
# IPCM_INITIAL_DATA points at a folder holding them; the rest always run.
DATA = Path(os.getenv("IPCM_INITIAL_DATA") or os.getenv("UFUQ_INITIAL_DATA") or "/nonexistent")   # UFUQ_… = name before v5.1
needs_files = unittest.skipUnless((DATA / "Imam_Muslim_Master_Schedule.xlsx").exists(), "set IPCM_INITIAL_DATA to the folder with the IMR Excel files")
SAMPLE_XLSX = DATA / "Imam_Muslim_Master_Schedule.xlsx"


def other_project():
    """A second, empty project created only inside the tests (the application ships with the IMR files only)."""
    from apps.accounts.models import ProjectMembership
    p, _ = Project.objects.get_or_create(code="TST", defaults={"name": "Test project", "business_unit": "Infrastructure BU"})
    u, created = User.objects.get_or_create(email="pcm.tst@aicc.example", defaults={"username": "pcm.tst@aicc.example", "full_name": "TST PCM"})
    if created:
        u.set_password("IPCM@2026")
        u.save()
    ProjectMembership.objects.get_or_create(project=p, user=u, defaults={"role": "PCM"})
    return p


@needs_files
class IPCMFlows(APITestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def login(self, email):
        r = self.client.post("/api/auth/login/", {"email": email, "password": "IPCM@2026"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + r.data["access"])
        return r.data["user"]

    def setUp(self):
        from apps.lookahead.tests import relax_import_checks
        relax_import_checks()
        from django.core.cache import cache
        cache.clear()  # throttle counters
        self.imr = Project.objects.get(code="IMR")
        self.base = f"/api/projects/{self.imr.pk}"

    def test_access_is_per_project(self):
        other_project()
        me = self.login("pcm.tst@aicc.example")
        self.assertEqual([m["code"] for m in me["memberships"]], ["TST"])
        self.assertEqual(self.client.get(self.base + "/activities/").status_code, 403)
        self.assertEqual(len(self.client.get("/api/projects/").data), 1)
        self.login("vp.of.project.management@aicc.example")
        self.assertEqual(len(self.client.get("/api/projects/").data), Project.objects.count())

    def test_register_paging_filters_and_summary(self):
        self.login("project.director.imr@aicc.example")
        r = self.client.get(self.base + "/activities/?page_size=50&status=Uncontrolled&window=v4w")
        self.assertEqual(r.status_code, 200)
        self.assertLessEqual(len(r.data["results"]), 50)
        self.assertTrue(all(a["status"] == "Uncontrolled" for a in r.data["results"]))
        s = self.client.get(self.base + "/summary/?horizon=v4m").data
        self.assertAlmostEqual(s["total"] / 1e6, 77.31, places=1)        # budgeted total cost of the 1,265 activities of the 4-month file
        self.assertAlmostEqual(s["uncontrolled"] / 1e6, 29.97, places=1)
        self.assertEqual(s["activities"], 1265)

    def test_pcm_to_pd_cycle_and_import_lock(self):
        self.login("project.controls.manager.imr@aicc.example")
        a = self.client.get(self.base + "/activities/?page_size=1&window=v4w&status=Controlled").data["results"][0]
        r = self.client.patch(f"{self.base}/activities/{a['id']}/", {"changes": {"c_site": True, "r_site": "Checked on site", "d_site": "2030-01-05"}, "submit": True}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.data["approval"], "submitted")
        # imported values are locked for PCM
        self.assertEqual(self.client.post(f"{self.base}/activities/{a['id']}/pd-update/", {"changes": {"budget": 1}, "note": "x"}, format="json").status_code, 403)
        self.login("project.director.imr@aicc.example")
        r = self.client.post(f"{self.base}/activities/{a['id']}/approve/")
        self.assertEqual(r.data["approval"], "approved")
        self.assertEqual({x["key"]: x["remarks"] for x in r.data["checked"]}["site"], "Checked on site")
        r = self.client.post(f"{self.base}/activities/{a['id']}/pd-update/", {"changes": {"budget": "150000"}, "note": "Re-allocation"}, format="json")
        self.assertEqual(r.data["budget"], 150000.0)

    def test_acceptance_cycle_with_cost_reduction(self):
        self.login("project.director.imr@aicc.example")
        made = self.client.post(self.base + "/cases/", {"horizon": "v4m"}, format="json").data
        self.assertGreater(made["created"], 0)
        cid = made["cases"][0]["id"]
        url = f"{self.base}/cases/{cid}/decide/"
        self.assertEqual(self.client.post(url, {"action": "accept"}, format="json").status_code, 403)  # PD cannot decide
        self.login("vp.of.project.management@aicc.example")
        self.assertEqual(self.client.post(url, {"action": "accept"}, format="json").data["step"], "ceo")
        self.login("ceo.infrastructure.bu@aicc.example")
        self.assertEqual(self.client.post(url, {"action": "reduce", "note": "Too high", "target": 100000}, format="json").data["step"], "cr")
        self.login("project.director.imr@aicc.example")
        self.assertEqual(self.client.post(url, {"action": "respond", "note": "Resequence", "saving": 100000}, format="json").data["step"], "ceo")
        self.login("ceo.infrastructure.bu@aicc.example")
        self.client.post(url, {"action": "accept"}, format="json")
        self.login("board.member@aicc.example")
        d = self.client.post(url, {"action": "accept"}, format="json").data
        self.assertEqual(d["step"], "done")
        self.assertEqual(d["savings"], 100000.0)

    def test_site_departments_work_on_constraints(self):
        self.login("engineering.coordinator.imr@aicc.example")
        r = self.client.get(f"/api/projects/{self.imr.pk}/controls/constraints/")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.data["count"] > 0)
        self.login("procurement.officer.imr@aicc.example")
        self.assertEqual(self.client.get(f"/api/projects/{self.imr.pk}/controls/constraints/").status_code, 200)

    def test_admin_lookups_users_reports(self):
        self.login("system.administrator@aicc.example")
        lists = self.client.get("/api/lookups/").data["lists"]
        self.assertEqual({l["key"] for l in lists}, {"status", "action_by", "c_category", "bu"})   # 6.0: no engineering / procurement lists
        self.assertEqual(self.client.get("/api/users/?page_size=10").data["count"], User.objects.count())
        self.assertEqual(self.client.get(f"/api/reports/{self.imr.pk}/lookahead.xlsx").status_code, 200)
        self.assertEqual(self.client.get("/api/reports/portfolio.xlsx").status_code, 200)
        self.assertGreaterEqual(self.client.get("/api/alerts/").status_code, 200)

    def test_new_project_without_pd_and_pcm(self):
        """6.7: the Project Director and the PCM are optional when a project is created; they are assigned later."""
        self.login("system.administrator@aicc.example")
        r = self.client.post("/api/projects/", {"code": "nrl", "name": "No roles yet", "pd_id": "", "pcm_id": ""}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual((r.data["code"], r.data["pd"], r.data["pcm"]), ("NRL", [], []))
        pd = User.objects.get(email="project.director.imr@aicc.example")
        r = self.client.post("/api/projects/", {"code": "ONE", "name": "PD only", "pd_id": pd.id}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual([x["id"] for x in r.data["pd"]], [pd.id])
        self.assertEqual(self.client.post("/api/projects/", {"code": "TWO", "name": "Same person", "pd_id": pd.id, "pcm_id": pd.id}, format="json").status_code, 400)
        self.assertEqual(self.client.post("/api/projects/", {"code": "", "name": "No code"}, format="json").status_code, 400)
        p = Project.objects.get(code="NRL")                                       # assigned later from the team panel
        r = self.client.post(f"/api/projects/{p.pk}/team/", {"user_id": pd.id, "role": "PD"}, format="json")
        self.assertIn(r.status_code, (200, 201), r.content)

    def test_excel_import_into_new_project(self):
        if not SAMPLE_XLSX.exists():
            self.skipTest("sample workbook not present")
        silz = other_project()  # empty, unlocked project
        self.login("pcm.tst@aicc.example")
        with open(SAMPLE_XLSX, "rb") as f:
            r = self.client.post(f"/api/projects/{silz.pk}/imports/", {"file": f, "kind": "ms", "preview": "0"}, format="multipart")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.data["new"], 9589)
        self.assertTrue(r.data["baseline"])                      # the first master schedule is the baseline
        silz.refresh_from_db()
        self.assertTrue(silz.import_locked)
        with open(SAMPLE_XLSX, "rb") as f:  # master schedule locked for PCM now
            self.assertEqual(self.client.post(f"/api/projects/{silz.pk}/imports/", {"file": f, "kind": "ms"}, format="multipart").status_code, 403)
        with open(SAMPLE_XLSX.parent / "4_Weeks_Look_Ahead.xlsx", "rb") as f:   # weekly look-ahead stays open to the PCM
            self.assertEqual(self.client.post(f"/api/projects/{silz.pk}/imports/", {"file": f, "kind": "4w"}, format="multipart").status_code, 200)


class SecurityTests(APITestCase):
    """OWASP-oriented checks: authentication hardening, access control, safe errors and exports."""
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def setUp(self):
        from apps.lookahead.tests import relax_import_checks
        relax_import_checks()
        from django.core.cache import cache
        cache.clear()

    def _login(self, email, pw="IPCM@2026"):
        return self.client.post("/api/auth/login/", {"email": email, "password": pw}, format="json")

    def test_lockout_after_repeated_failures_and_generic_message(self):
        email = "engineering.coordinator.imr@aicc.example"
        for _ in range(5):
            r = self._login(email, "wrong-password")
            self.assertEqual(r.status_code, 401)
            self.assertEqual(r.data["detail"], "E-mail or password is incorrect.")
        self.assertEqual(self._login("nobody@aicc.example", "x").data["detail"], "E-mail or password is incorrect.")
        self.assertEqual(self._login(email).status_code, 429)  # locked even with the right password
        u = User.objects.get(email=email)
        self.assertIsNotNone(u.locked_until)

    def test_logout_revokes_refresh_token(self):
        r = self._login("project.director.imr@aicc.example")
        refresh = r.data["refresh"]
        self.assertEqual(self.client.post("/api/auth/logout/", {"refresh": refresh}, format="json").status_code, 204)
        self.assertEqual(self.client.post("/api/auth/refresh/", {"refresh": refresh}, format="json").status_code, 401)

    def test_refresh_rotation_blacklists_old_token(self):
        refresh = self._login("project.director.imr@aicc.example").data["refresh"]
        self.assertEqual(self.client.post("/api/auth/refresh/", {"refresh": refresh}, format="json").status_code, 200)
        self.assertEqual(self.client.post("/api/auth/refresh/", {"refresh": refresh}, format="json").status_code, 401)

    def test_unauthenticated_and_cross_project_access_denied(self):
        imr = Project.objects.get(code="IMR")
        self.assertEqual(self.client.get(f"/api/projects/{imr.pk}/activities/").status_code, 401)
        other_project()
        r = self._login("pcm.tst@aicc.example")
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + r.data["access"])
        self.assertEqual(self.client.get(f"/api/projects/{imr.pk}/activities/").status_code, 403)
        self.assertEqual(self.client.get("/api/users/").status_code, 403)

    def test_portfolio_scope_is_read_only(self):
        r = self._login("vp.of.project.management@aicc.example")
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + r.data["access"])
        self.assertEqual(self.client.get("/api/projects/0/activities/").status_code, 200)
        self.assertEqual(self.client.get("/api/projects/0/summary/?horizon=v4m").status_code, 200)
        self.assertEqual(self.client.post("/api/projects/0/activities/bulk/", {"ids": [1], "action": "approve"}, format="json").status_code, 403)

    def test_user_ordering_whitelist_and_admin_password_policy(self):
        r = self._login("system.administrator@aicc.example")
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + r.data["access"])
        self.assertEqual(self.client.get("/api/users/?ordering=password").status_code, 200)  # ignored, not used for sorting
        bad = self.client.post("/api/users/", {"email": "new.user@aicc.example", "full_name": "New User", "password": "12345678"}, format="json")
        self.assertEqual(bad.status_code, 400)
        ok = self.client.post("/api/users/", {"email": "new.user@aicc.example", "full_name": "New User", "password": "Long-Enough-Pass-2026"}, format="json")
        self.assertEqual(ok.status_code, 201)

    def test_security_headers_and_formula_escaping(self):
        from apps.core.excel import safe_cell
        r = self.client.get("/api/health/")
        self.assertEqual(r["X-Content-Type-Options"], "nosniff")
        self.assertIn("default-src 'none'", r["Content-Security-Policy"])
        self.assertEqual(r["Cache-Control"], "no-store")
        self.assertEqual(safe_cell("=HYPERLINK(\"http://x\")"), "'=HYPERLINK(\"http://x\")")
        self.assertEqual(safe_cell("Normal text"), "Normal text")

    def test_upload_rejects_non_excel(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        r = self._login("project.director.imr@aicc.example")
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + r.data["access"])
        imr = Project.objects.get(code="IMR")
        f = SimpleUploadedFile("evil.xlsx", b"<script>alert(1)</script>", content_type="application/vnd.ms-excel")
        r = self.client.post(f"/api/projects/{imr.pk}/imports/", {"file": f, "kind": "4w", "preview": "1"}, format="multipart")
        self.assertEqual(r.status_code, 400)


class DataRulesTests(APITestCase):
    """Import & data rules: duplicates, required fields, record validation and the data-quality check."""
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def setUp(self):
        from apps.lookahead.tests import relax_import_checks
        relax_import_checks()
        from django.core.cache import cache
        cache.clear()
        r = self.client.post("/api/auth/login/", {"email": "project.director.imr@aicc.example", "password": "IPCM@2026"}, format="json")
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + r.data["access"])
        self.p = Project.objects.get(code="IMR")

    def test_lookahead_columns_any_order_any_sheet(self):
        """A workbook whose first sheet is a raw P6 export (also with “Activity ID”), whose look-ahead headers start on row 3,
        are in a different order and use other capitals / spacing / line breaks, still imports from the right sheet."""
        import io
        from openpyxl import Workbook
        wb = Workbook()
        raw = wb.active
        raw.title = "Sheet2"
        raw.append(["Activity ID", "Activity Name", "Start", "Finish", "Activity Status"])
        raw.append(["X-1", "Raw export row", "2026-01-01", "2026-01-02", "Not Started"])
        la = wb.create_sheet("4 Months Look Ahead")
        la.append([None])
        la.append(["Look-ahead"])
        la.append([None, "readiness  STATUS ", "Activity\nName", "ACTIVITY ID", "Finish", "Start", "Material (Procurement)", "Major Wbs", "sub wbs",
                   "Financial", "Budgeted Total Cost", "Critical", "Activity Status", "Remarks", "Action Date"])
        la.append([None, "Uncontrolled ", "Test activity", "T-1", "2026-02-10", "2026-02-01", True, "NOC", "Permit", False, 0, 5, "Not Started", "test", None])   # test-only row
        b = io.BytesIO(); wb.save(b); b.seek(0); b.name = "la.xlsx"
        r = self.client.post(f"/api/projects/{self.p.pk}/imports/", {"file": b, "kind": "4m", "preview": "1", "period": "2026-02-01", "schedule": "int"}, format="multipart")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["sheet"], "4 Months Look Ahead")
        self.assertEqual(r.data["rows"], 1)
        for c in ("Readiness Status", "Activity Name", "Activity ID", "Work Category (Major WBS)", "Work Package (Sub-WBS)", "Financial"):
            self.assertIn(c, r.data["mapped"])
        self.assertEqual(r.data["by_status"]["Uncontrolled"]["count"], 1)

    def test_hidden_sheets_and_columns_follow_settings(self):
        """Hidden sheets and hidden columns are ignored (System settings → Excel imports); clearing the options reads them."""
        import io
        from openpyxl import Workbook
        from apps.core.models import SystemSetting
        RS = "Remarks for Site, Space & Access (PM)"
        H = ["Activity ID", "Activity Name", "Start", "Finish", "Readiness Status", RS]
        wb = Workbook()
        vis = wb.active
        vis.title = "4 Months Look Ahead"
        vis.append(H)
        vis.append(["V-1", "Visible activity", "2026-02-01", "2026-02-10", "No Issue", "hidden remark"])   # test-only row
        vis.column_dimensions["F"].hidden = True          # the constraint's remarks column hidden
        old = wb.create_sheet("Old copy")
        old.append(H + ["Financial", "Critical", "Activity Status"])   # a better match, but hidden
        old.append(["O-1", "Old activity", "2026-01-01", "2026-01-10", "Controlled", "", True, 1, "Not Started"])
        old.sheet_state = "hidden"
        b = io.BytesIO(); wb.save(b)

        def preview():
            f = io.BytesIO(b.getvalue()); f.name = "la.xlsx"
            return self.client.post(f"/api/projects/{self.p.pk}/imports/", {"file": f, "kind": "4m", "preview": "1", "period": "2026-02-01", "schedule": "int"}, format="multipart")
        r = preview()
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["sheet"], "4 Months Look Ahead")
        self.assertEqual(r.data["ignored_sheets"], ["Old copy"])
        self.assertEqual(r.data["ignored_columns"], [RS])
        self.assertNotIn(RS, r.data["mapped"])
        s = SystemSetting.get()
        s.import_skip_hidden_sheets = s.import_skip_hidden_columns = False
        s.save()
        r = preview()
        self.assertEqual(r.data["sheet"], "Old copy")
        self.assertEqual(r.data["ignored_sheets"], [])
        self.assertIn(RS, r.data["mapped"])

    HEAD = ["Major Wbs", "Sub-Wbs", "Activity ID", "Activity Name", "Budgeted Total Cost", "Start", "Finish", "Critical", "Activity Status", "Readiness Status"]

    def _la_file(self, rows):
        import io
        from openpyxl import Workbook
        wb = Workbook()
        ws = wb.active
        ws.title = "4 Weeks Look Ahead"
        ws.append(self.HEAD)
        for r in rows:
            ws.append(r)
        b = io.BytesIO()
        wb.save(b)
        b.seek(0)
        b.name = "la.xlsx"
        return b

    def _post(self, rows, preview):
        return self.client.post(f"/api/projects/{self.p.pk}/imports/", {"file": self._la_file(rows), "kind": "4w", "preview": "1" if preview else "0",
                                                                        "period": "2030-01-06", "schedule": "int"}, format="multipart")

    def _set_rules(self, kind, **kw):
        from apps.core import datarules
        datarules.save_rules({kind: kw})

    def _row(self, aid, name, start="2030-01-07", finish="2030-01-20"):   # test-only rows
        return ["Roads", "Civil", aid, name, 1000, start, finish, 5, "Not Started", "No Issue"]

    def test_duplicates_block_then_keep_last(self):
        rows = [self._row("T-1", "Title A"), self._row("T-1", "Title B")]
        r = self._post(rows, True)
        self.assertEqual(len(r.data["quality"]["duplicates"]), 1)
        r = self._post(rows, False)
        self.assertEqual(r.status_code, 400)
        self.assertIn("more than once", r.data["detail"])
        self.assertIn("report", r.data)
        self._set_rules("la", duplicates="last")
        r = self._post(rows, False)
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(self.p.activities.get(activity_id="T-1").name, "Title B")

    def test_required_and_date_errors_block_or_skip(self):
        rows = [self._row("T-2", ""),                                              # name missing
                self._row("T-3", "Ok", "2030-01-20", "2030-01-07"),                 # finish before start
                self._row("T-5", "Ok")]
        r = self._post(rows, True)
        q = r.data["quality"]
        self.assertEqual(q["error_rows"], 2)
        msgs = " ".join(i["message"] for i in q["issues"])
        self.assertIn("Activity Name is required", msgs)
        self.assertIn("is before Start", msgs)
        self._set_rules("la", errors="skip")
        r = self._post(rows, False)
        self.assertEqual(r.status_code, 200, r.data)
        self.assertTrue(self.p.activities.filter(activity_id="T-5").exists())
        self.assertFalse(self.p.activities.filter(activity_id__in=["T-2", "T-3"]).exists())

    def test_form_validation_returns_field_errors(self):
        a = self.p.activities.filter(in_4w=True, status="Controlled").first()
        r = self.client.post(f"/api/projects/{self.p.pk}/activities/{a.pk}/pd-update/", {"changes": {"status": "No Issue"}, "note": "x"}, format="json")
        if a.checked():
            self.assertEqual(r.status_code, 400)
            self.assertIn("status", r.data["errors"])
        r = self.client.post(f"/api/projects/{self.p.pk}/activities/{a.pk}/pd-update/", {"changes": {"start": "not a date"}, "note": "x"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_rules_endpoint_and_quality(self):
        r = self.client.get("/api/data-rules/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("required", r.data["la"]["rules"])
        self.assertEqual(set(r.data), {"ms", "la"})
        self.assertEqual(self.client.put("/api/data-rules/", {"la": {"duplicates": "first"}}, format="json").status_code, 403)  # PD is not admin
        r = self.client.get(f"/api/projects/{self.p.pk}/quality/?kind=la")
        self.assertEqual(r.status_code, 200)
        self.assertIn("similar", r.data)
        self.assertEqual(self.client.get(f"/api/projects/{self.p.pk}/quality/?kind=proc").status_code, 400)


    def test_each_check_can_be_switched_off(self):
        """v6.4: every data check has its own switch; a check switched off no longer reports, the checks kept in
        Settings follow the same switch, and the old 'date checks off' setting still reads as those checks off."""
        import datetime as d
        from apps.core import datarules as dr
        from apps.core.models import SystemSetting
        row = {"activity_id": "A-1", "activity_name": "x", "start": d.date(2026, 3, 10), "finish": d.date(2026, 3, 1),
               "status": "Controlled", "activity_status": "Not Started", "c_mat": True, "r_mat": "r", "d_mat": d.date(2026, 3, 20)}
        msgs = lambda: " | ".join(m for _f, _l, m in dr.check_record("la", row))
        on = dr.enabled("la")
        self.assertIn("finish_after_start", on)
        self.assertNotIn("action_before_start", on)          # new check, off until switched on
        before = msgs()
        self.assertNotIn("after the activity Start", before)
        dr.save_rules({"la": {"checks": {"finish_after_start": False, "action_before_start": True, "data_date": True}}})
        after = msgs()
        self.assertNotEqual(before, after)
        self.assertIn("after the activity Start", after)
        self.assertTrue(len([m for m in before.split(" | ") if m not in after]) >= 1)   # the finish/start message is gone
        self.assertTrue(SystemSetting.get().la_4m_data_date_check)                     # the Settings field follows the switch
        dr.save_rules({"la": {"checks": {"data_date": False}}})
        self.assertFalse(SystemSetting.get().la_4m_data_date_check)
        from django.core.exceptions import ValidationError as VE
        from rest_framework.exceptions import ValidationError as DVE
        with self.assertRaises((VE, DVE)):
            dr.save_rules({"la": {"checks": {"no_such_check": True}}})
        s = SystemSetting.get(); s.import_rules = {"ms": {"date_checks": False}}; s.save()   # value stored before v6.4
        self.assertFalse(dr.checks("ms")["finish_after_start"])
        self.assertTrue(dr.checks("ms")["readable"])


class CurrencyTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def setUp(self):
        from apps.lookahead.tests import relax_import_checks
        relax_import_checks()
        from django.core.cache import cache
        cache.clear()

    def _as(self, email):
        r = self.client.post("/api/auth/login/", {"email": email, "password": "IPCM@2026"}, format="json")
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + r.data["access"])

    def test_switch_to_usd_converts_text_and_reports(self):
        import io
        from openpyxl import load_workbook
        self._as("system.administrator@aicc.example")
        self.assertEqual(self.client.put("/api/settings/", {"currency": "EUR"}, format="json").status_code, 400)
        r = self.client.put("/api/settings/", {"currency": "USD", "usd_rate": "3.75"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["currency"], "USD")
        self.assertEqual(self.client.get("/api/meta/").data["settings"]["currency"], "USD")
        self._as("project.director.imr@aicc.example")
        imr = Project.objects.get(code="IMR")
        s = self.client.get(f"/api/projects/{imr.pk}/summary/?horizon=v4m").data
        self.assertNotIn("SAR", s["headline"])                    # amounts are numbers; the screen and reports format the currency
        x = self.client.get(f"/api/reports/{imr.pk}/summary.xlsx?horizon=v4m")
        wb = load_workbook(io.BytesIO(b"".join(x.streaming_content) if hasattr(x, "streaming_content") else x.content))
        txt = " ".join(str(c.value) for ws in wb for row in ws.iter_rows() for c in row if c.value)
        self.assertIn("(USD)", txt)


class MoneyScaleTests(APITestCase):
    """System settings → Amounts shown as: auto / K / M / full."""

    def test_money_text_scales(self):
        from apps.core.currency import money_text
        sar = ("SAR", 3.75)
        self.assertEqual(money_text(19_940_312, sar, "auto"), "19.94 M SAR")
        self.assertEqual(money_text(850_512, sar, "auto"), "850.51 K SAR")
        self.assertEqual(money_text(820, sar, "auto"), "820 SAR")
        self.assertEqual(money_text(820, sar, "K"), "0.82 K SAR")
        self.assertEqual(money_text(850_512, sar, "M"), "0.85 M SAR")
        self.assertEqual(money_text(19_940_312, sar, "full"), "19,940,312 SAR")
        self.assertEqual(money_text(3_750, ("USD", 3.75), "auto"), "1.00 K USD")

    def test_setting_saved_validated_and_audited(self):
        from apps.accounts.models import User
        from apps.core.models import AuditLog, SystemSetting
        admin = User.objects.create(username="scale.admin", email="scale.admin@aicc.example", full_name="Scale Admin", is_superuser=True, is_staff=True, global_role="ADMIN")
        self.client.force_authenticate(admin)
        self.assertEqual(SystemSetting.get().money_scale, "auto")
        self.assertEqual(self.client.put("/api/settings/", {"money_scale": "B"}, format="json").status_code, 400)
        r = self.client.put("/api/settings/", {"money_scale": "full"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["money_scale"], "full")
        self.assertEqual(self.client.get("/api/meta/").data["settings"]["money_scale"], "full")
        self.assertTrue(AuditLog.objects.filter(entity="settings", changes__contains=[{"field": "money_scale", "from": "auto", "to": "full"}]).exists())


class NoIssueConfirmationTests(APITestCase):
    """6.14: the PCM sends the look-ahead for confirmation; the PM classifies No Issue activities (24 h, then automatic);
    Not Confirmed goes to the PCM / PD, who return it or classify it as a constraint. Notifications in the app only."""
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def setUp(self):
        from apps.lookahead.tests import relax_import_checks
        relax_import_checks()
        from django.core.cache import cache
        cache.clear()
        self.imr = Project.objects.get(code="IMR")
        self.base = f"/api/projects/{self.imr.pk}"

    def _as(self, email):
        r = self.client.post("/api/auth/login/", {"email": email, "password": "IPCM@2026"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + r.data["access"])

    def _request(self):
        self._as("project.controls.manager.imr@aicc.example")
        r = self.client.post(self.base + "/no-issue/request/", {"note": "Week 32"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        return r.data

    def test_request_classify_and_inbox(self):
        from apps.core.models import Notification
        from apps.lookahead.models import Activity
        self._as("project.manager.imr@aicc.example")
        self.assertEqual(self.client.post(self.base + "/no-issue/request/").status_code, 403)          # only the PCM sends it
        d = self._request()
        self.assertEqual(d["request"]["status"], "open")
        sent = d["request"]["no_issue_sent"]
        self.assertGreater(sent, 0)
        self.assertEqual(d["pending"], sent)
        pm = User.objects.get(email="project.manager.imr@aicc.example")
        pd = User.objects.get(email="project.director.imr@aicc.example")
        self.assertTrue(Notification.objects.filter(user=pm, title__contains="No Issue confirmation request", cc=False).exists())
        self.assertTrue(Notification.objects.filter(user=pd, title__contains="look-ahead confirmation request").exists())
        ni = list(Activity.objects.filter(project=self.imr, ni_state="pending").values_list("pk", flat=True)[:3])
        other = Activity.objects.filter(project=self.imr).exclude(status="No Issue").first()
        # the PD does not classify; the PM does
        self._as("project.director.imr@aicc.example")
        self.assertEqual(self.client.post(self.base + "/activities/bulk/", {"action": "classify", "decision": "confirmed", "ids": ni}, format="json").status_code, 403)
        self.assertTrue(any(x["project"] == "IMR" for x in self.client.get("/api/inbox/").data["lookahead"]))
        r = self.client.post(self.base + "/no-issue/confirm-lookahead/", {"note": "OK"}, format="json")
        self.assertEqual(r.data["request"]["status"], "confirmed")
        self._as("project.manager.imr@aicc.example")
        self.assertTrue(any(x["project"] == "IMR" and x["count"] == sent for x in self.client.get("/api/inbox/").data["no_issue"]))
        r = self.client.post(self.base + "/activities/bulk/", {"action": "classify", "decision": "confirmed", "ids": ni[:2] + [other.pk]}, format="json")
        self.assertEqual((r.status_code, r.data["affected"], r.data["skipped"]), (200, 2, 1))
        a = self.client.get(f"{self.base}/activities/{ni[0]}/").data
        self.assertEqual((a["no_issue_confirmation"], a["ni_state"], a["ni_confirmed_by"]), ("Confirmed", "confirmed", pm.full_name))
        # Not Confirmed needs notes and goes to the PCM and PD
        self.assertEqual(self.client.post(f"{self.base}/activities/{ni[2]}/classify/", {"decision": "not_confirmed"}, format="json").status_code, 400)
        r = self.client.post(f"{self.base}/activities/{ni[2]}/classify/", {"decision": "not_confirmed", "note": "Shop drawings not approved"}, format="json")
        self.assertEqual(r.data["ni_state"], "not_confirmed")
        pcm = User.objects.get(email="project.controls.manager.imr@aicc.example")
        self.assertTrue(Notification.objects.filter(user=pcm, title__contains="Not Confirmed by the PM").exists())
        self.assertTrue(Notification.objects.filter(user=pd, title__contains="Not Confirmed by the PM").exists())
        st = self.client.get(self.base + "/activities/stats/").data["no_issue"]
        self.assertEqual((st["confirmed"] >= 2, st["not_confirmed"]), (True, 1))
        self.assertEqual(self.client.get(self.base + "/activities/", {"confirmation": "not_confirmed"}).data["count"], 1)
        # a classified activity cannot be classified again
        self.assertEqual(self.client.post(f"{self.base}/activities/{ni[0]}/classify/", {"decision": "not_confirmed", "note": "x"}, format="json").status_code, 400)

    def test_return_classify_as_constraint_and_auto_confirm(self):
        import datetime as _dt
        from django.utils import timezone
        from apps.controls.models import Constraint
        from apps.lookahead import noissue
        from apps.lookahead.models import Activity
        self._request()
        a, b, c = Activity.objects.filter(project=self.imr, ni_state="pending")[:3]
        self._as("project.manager.imr@aicc.example")
        r = self.client.post(self.base + "/activities/bulk/", {"action": "classify", "decision": "not_confirmed", "note": "Permit missing", "ids": [a.pk, b.pk]}, format="json")
        self.assertEqual(r.data["affected"], 2)
        # the PM cannot review; the PD returns one for confirmation
        self.assertEqual(self.client.post(f"{self.base}/activities/{a.pk}/review/", {"decision": "return", "note": "x"}, format="json").status_code, 403)
        self._as("project.director.imr@aicc.example")
        self.assertEqual(self.client.post(f"{self.base}/activities/{a.pk}/review/", {"decision": "return"}, format="json").status_code, 400)
        r = self.client.post(f"{self.base}/activities/{a.pk}/review/", {"decision": "return", "note": "Permit issued yesterday — check again"}, format="json")
        self.assertEqual((r.status_code, r.data["ni_state"]), (200, "pending"))
        self.assertTrue(r.data["ni_review_note"])
        # the PCM classifies the other as an Uncontrollable constraint with an action date and details
        self._as("project.controls.manager.imr@aicc.example")
        day = (timezone.localdate() + _dt.timedelta(days=10)).isoformat()
        bad = self.client.post(f"{self.base}/activities/{b.pk}/review/", {"decision": "classify", "control": "Maybe", "column": "zz"}, format="json")
        self.assertEqual(set(bad.data["errors"]), {"control", "column", "action_date", "note"})
        r = self.client.post(f"{self.base}/activities/{b.pk}/review/", {"decision": "classify", "control": "Uncontrolled", "column": "permits",
                                                                         "action_date": day, "note": "Municipality permit pending"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        b.refresh_from_db()
        self.assertEqual((b.status, b.c_permits, b.d_permits.isoformat(), b.r_permits, b.ni_state), ("Uncontrolled", True, day, "Municipality permit pending", ""))
        k = Constraint.objects.get(project=self.imr, source="register", schedule=b.schedule, column="permits")
        self.assertTrue(k.lines.filter(activity=b, status="open", action_date=day).exists())
        self.assertEqual(k.owner_party, "Interface")
        # 24 hours later the activities still awaiting the PM are Confirmed automatically
        later = timezone.now() + _dt.timedelta(hours=25)
        n = noissue.auto_confirm(later)
        self.assertGreater(n, 0)
        a.refresh_from_db(); c.refresh_from_db()
        self.assertEqual((a.ni_state, a.ni_auto, c.ni_state, c.ni_auto), ("confirmed", True, "confirmed", True))
        self.assertEqual(noissue.auto_confirm(later), 0)
        # the PD's overdue look-ahead confirmation: one notice
        self.assertEqual(noissue.lookahead_overdue(later), 1)
        self.assertEqual(noissue.lookahead_overdue(later), 0)

    def test_a_new_readiness_clears_the_classification(self):
        from apps.lookahead.models import Activity
        a = Activity.objects.filter(project=self.imr, status="No Issue").first()
        a.ni_state, a.ni_confirmed = "confirmed", True
        a.save()
        a.status = "Controlled"
        a.save()
        a.refresh_from_db()
        self.assertEqual((a.ni_state, a.ni_confirmed, a.no_issue_confirmation), ("", False, None))
        a.status = "No Issue"
        a.save()
        self.assertEqual(a.no_issue_confirmation, "Not requested")

    def test_summary_counts(self):
        self._as("project.director.imr@aicc.example")
        s = self.client.get(self.base + "/summary/?horizon=v4w").data["no_issue_confirmation"]
        self.assertEqual(s["confirmed"], 0)
        d = self.client.get(self.base + "/no-issue/").data
        self.assertTrue(d["can"]["confirm_lookahead"])
        self.assertFalse(d["can"]["request_confirmation"])
        self.assertEqual(d["total"], d["not_requested"])


from django.core import mail as _mail
from django.test import override_settings


@override_settings(IPCM_EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", IPCM_EMAIL_ASYNC=False)
class EmailNotificationTests(APITestCase):
    """System settings → E-mail notifications: admin-only, encrypted password, role / level filters, step-by-step test."""
    def setUp(self):
        from apps.accounts import roles as _R
        _R.invalidate()
        self.admin = User.objects.create(username="mail.admin", email="mail.admin@aicc.example", full_name="Mail Admin", is_superuser=True, is_staff=True, global_role="ADMIN")
        self.vp = User.objects.create(username="mail.vp", email="mail.vp@aicc.example", full_name="Mail VP", global_role="VP")
        self.hq = User.objects.create(username="mail.hq", email="mail.hq@aicc.example", full_name="Mail HQ", global_role="BOARD")
        self.client.force_authenticate(self.admin)

    def _enable(self, **kw):
        body = {"enabled": True, "host": "smtp.example.com", "port": 587, "security": "starttls", "username": "ipcm@example.com",
                "password": "S3cret!pw", "from_email": "ipcm@example.com", "app_url": "https://ayn-ipcm.onrender.com", "roles": ["VP"], **kw}
        r = self.client.put("/api/settings/email/", body, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        return r.data

    def test_admin_only_and_password_encrypted(self):
        from apps.core import mailer
        from apps.core.models import EmailSetting
        d = self._enable()
        self.assertTrue(d["password_set"])
        self.assertNotIn("password", d)
        es = EmailSetting.get()
        self.assertNotIn("S3cret", es.password_enc)
        self.assertEqual(mailer.decrypt(es.password_enc), "S3cret!pw")
        self.assertNotIn("host", self.client.get("/api/meta/").data["settings"])       # never in the settings every user reads
        self.client.force_authenticate(self.vp)
        self.assertEqual(self.client.get("/api/settings/email/").status_code, 403)
        self.assertEqual(self.client.post("/api/settings/email/test/", {"to": "a@b.co"}, format="json").status_code, 403)

    def test_validation(self):
        r = self.client.put("/api/settings/email/", {"enabled": True, "host": "http://smtp x", "port": 70000, "from_email": "nope", "roles": ["XX"]}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(set(r.data["errors"]), {"host", "port", "from_email", "roles"})

    def test_notifications_emailed_to_selected_roles_and_levels(self):
        from apps.core.services import notify
        self._enable(min_level="warning")
        with self.captureOnCommitCallbacks(execute=True):
            notify([self.vp, self.hq], "Case C-1 waiting for your decision", "Accept or require cost reduction", "warning", None, "/p/IMR/lookahead/acceptance/1")
        self.assertEqual(len(_mail.outbox), 1)                       # HQ is not a selected role
        m = _mail.outbox[0]
        self.assertEqual(m.to, ["mail.vp@aicc.example"])
        self.assertIn("Case C-1", m.subject)
        self.assertIn("https://ayn-ipcm.onrender.com/p/IMR/lookahead/acceptance/1", m.body)
        with self.captureOnCommitCallbacks(execute=True):
            notify([self.vp], "For information only", "", "info")       # below "Warnings and urgent only"
        self.assertEqual(len(_mail.outbox), 1)

    def test_disabled_sends_nothing(self):
        from apps.core.services import notify
        self._enable(enabled=False)
        with self.captureOnCommitCallbacks(execute=True):
            notify([self.vp], "Anything", "", "danger")
        self.assertEqual(len(_mail.outbox), 0)

    def test_connection_test_reports_the_failing_step(self):
        self._enable()
        r = self.client.post("/api/settings/email/test/", {"to": "mail.admin@aicc.example", "host": "127.0.0.1", "port": 1, "security": "none", "timeout": 5}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertFalse(r.data["ok"])
        bad = [s for s in r.data["steps"] if not s["ok"]][0]
        self.assertEqual(bad["step"], "Connect")
        self.assertIn("refused", bad["detail"])
        self.assertTrue(r.data["hint"])
        r = self.client.post("/api/settings/email/test/", {"to": "x", "host": "a b"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("to", r.data["errors"])


class RolesAndPermissionsTests(APITestCase):
    """RBAC: checks use permissions; custom roles get exactly the permissions given; built-in roles change and restore."""
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def setUp(self):
        from apps.accounts import roles as _R
        _R.invalidate()
        from apps.lookahead.tests import relax_import_checks
        relax_import_checks()
        self.imr = Project.objects.get(code="IMR")
        self.admin = User.objects.get(email="system.administrator@aicc.example")
        self.client.force_authenticate(self.admin)

    def test_custom_project_role_gets_only_its_permissions(self):
        from apps.accounts.models import ProjectMembership
        from apps.lookahead.models import Activity
        r = self.client.post("/api/roles/", {"code": "QS", "name": "Quantity Surveyor", "scope": "project", "permissions": ["confirm_no_issue"]}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        qs = User.objects.create(username="qs@aicc.example", email="qs@aicc.example", full_name="QS One")
        self.assertEqual(self.client.post(f"/api/projects/{self.imr.pk}/team/", {"user_id": qs.pk, "role": "QS"}, format="json").status_code, 200)
        a = Activity.objects.filter(project=self.imr, status="No Issue").first()
        self.client.force_authenticate(qs)
        p = next(x for x in self.client.get("/api/projects/").data if x["code"] == "IMR")
        self.assertEqual(p["perms"], ["confirm_no_issue"])
        base = f"/api/projects/{self.imr.pk}/activities/"
        self.assertEqual(self.client.post(base + "bulk/", {"action": "confirm", "ids": [a.pk]}, format="json").data["affected"], 1)
        self.assertEqual(self.client.post(base + "bulk/", {"action": "approve", "ids": [a.pk]}, format="json").status_code, 403)
        # switched off: the role keeps its people but loses its permissions
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.patch("/api/roles/QS/", {"is_active": False}, format="json").status_code, 200)
        from apps.accounts import roles as R
        R.invalidate()
        self.client.force_authenticate(qs)
        b = Activity.objects.filter(project=self.imr, status="No Issue", ni_confirmed=False).first()
        self.assertEqual(self.client.post(base + "bulk/", {"action": "confirm", "ids": [b.pk]}, format="json").status_code, 403)
        # in use: cannot be deleted
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.delete("/api/roles/QS/").status_code, 400)
        ProjectMembership.objects.filter(user=qs).delete()
        self.assertEqual(self.client.delete("/api/roles/QS/").status_code, 204)

    def test_rules_for_roles(self):
        bad = self.client.post("/api/roles/", {"code": "X1", "name": "X", "scope": "project", "permissions": ["decide_case_vp"]}, format="json")
        self.assertEqual(bad.status_code, 400)
        self.assertIn("permissions", bad.data["errors"])
        self.assertEqual(self.client.post("/api/roles/", {"code": "pd", "name": "x", "scope": "project"}, format="json").status_code, 400)
        self.assertEqual(self.client.patch("/api/roles/ADMIN/", {"permissions": ["see_all_projects"]}, format="json").status_code, 400)   # keeps administer
        self.assertEqual(self.client.patch("/api/roles/ADMIN/", {"is_active": False}, format="json").status_code, 400)
        self.assertEqual(self.client.delete("/api/roles/VP/").status_code, 403)
        roles = {r["code"]: r for r in self.client.get("/api/roles/").data["roles"]}
        self.assertTrue({"SUPER", "PCM", "PD", "PM", "SITE", "FOCAL", "HOD", "PLAN", "VP", "CEO", "BOARD", "ADMIN"} <= set(roles))
        self.assertFalse({"ENG", "PROC", "VIEW", "HQ", "AUDIT"} & set(roles))                  # replaced by the 6.14 matrix
        self.assertNotIn("approve_readiness", roles["PCM"]["permissions"])      # separation of duties: preparer is not approver
        self.assertNotIn("draft_readiness", roles["PD"]["permissions"])
        self.assertNotIn("manage_constraints", roles["PD"]["permissions"])     # the PCM's exclusive authority
        self.assertEqual(roles["PLAN"]["permissions"], [])                      # Planner: read-only
        self.assertTrue(set(roles["PCM"]["permissions"]) <= set(roles["SUPER"]["permissions"]))   # Super Admin: every PCM permission
        u = User.objects.get(email="project.director.imr@aicc.example")
        self.client.force_authenticate(u)
        self.assertEqual(self.client.get("/api/roles/").status_code, 403)

    def test_custom_global_role_with_administer(self):
        self.assertEqual(self.client.post("/api/roles/", {"code": "ITADMIN", "name": "IT administrator", "scope": "global",
                                                          "permissions": ["administer", "see_all_projects"]}, format="json").status_code, 201)
        it = User.objects.create(username="it@aicc.example", email="it@aicc.example", full_name="IT Admin", global_role="ITADMIN")
        self.client.force_authenticate(it)
        self.assertEqual(self.client.get("/api/users/").status_code, 200)
        self.assertTrue(self.client.get("/api/auth/me/").data["is_admin"])


@override_settings(IPCM_EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", IPCM_EMAIL_ASYNC=False)
class EmailPerUserTests(APITestCase):
    def setUp(self):
        from apps.accounts import roles as _R
        _R.invalidate()
        self.admin = User.objects.create(username="pu.admin", email="pu.admin@aicc.example", full_name="PU Admin", is_superuser=True, is_staff=True, global_role="ADMIN")
        self.vp = User.objects.create(username="pu.vp", email="pu.vp@aicc.example", full_name="PU VP", global_role="VP")
        self.hq = User.objects.create(username="pu.hq", email="pu.hq@aicc.example", full_name="PU HQ", global_role="BOARD")
        self.client.force_authenticate(self.admin)
        r = self.client.put("/api/settings/email/", {"enabled": True, "host": "smtp.example.com", "port": 587, "security": "starttls", "from_email": "ipcm@example.com", "roles": ["VP"]}, format="json")
        self.assertEqual(r.status_code, 200, r.content)

    def test_person_switch_overrides_the_role(self):
        from apps.core.services import notify
        self.assertEqual(self.client.patch(f"/api/users/{self.vp.pk}/", {"email_notifications": "off"}, format="json").status_code, 200)
        self.assertEqual(self.client.patch(f"/api/users/{self.hq.pk}/", {"email_notifications": "on"}, format="json").status_code, 200)
        self.assertEqual(self.client.patch(f"/api/users/{self.hq.pk}/", {"email_notifications": "maybe"}, format="json").status_code, 400)
        with self.captureOnCommitCallbacks(execute=True):
            notify([self.vp, self.hq], "Something to know", "", "warning")
        self.assertEqual([m.to for m in _mail.outbox], [["pu.hq@aicc.example"]])
        d = self.client.get("/api/settings/email/").data
        self.assertEqual(d["user_overrides"], {"on": 1, "off": 1})
        self.assertEqual(d["roles"], ["VP"])


class ReadCacheTests(APITestCase):
    """apps.core.perf: cached answers are shared by people with the same role and recomputed after any change."""
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def setUp(self):
        from django.core.cache import caches
        caches["ipcm"].clear()
        self.imr = Project.objects.get(code="IMR")

    def test_cache_hit_shared_by_role_and_invalidated_by_a_change(self):
        from django.test.utils import CaptureQueriesContext
        from django.db import connection
        from apps.core import perf
        with self.settings(IPCM_READ_CACHE=True):
            self.client.force_authenticate(User.objects.get(email="project.director.imr@aicc.example"))
            url = f"/api/projects/{self.imr.pk}/summary/?horizon=v4m"
            first = self.client.get(url)
            self.assertEqual(first.status_code, 200)
            with CaptureQueriesContext(connection) as q:
                again = self.client.get(url, HTTP_ACCEPT_ENCODING="gzip")
            self.assertEqual(again.status_code, 200)
            self.assertEqual(again["Content-Encoding"], "gzip")
            self.assertLessEqual(len(q.captured_queries), 6)                     # auth + role + revision; no recomputation
            import gzip as gz, json
            self.assertEqual(json.loads(gz.decompress(again.content)), json.loads(first.content))
            # a change bumps the revision: the next read is recomputed
            rev = perf.revision()
            r = self.client.post("/api/notifications/", {"ids": []}, format="json")     # personal: no bump
            self.assertLess(r.status_code, 400)
            self.assertEqual(perf.revision(), rev)
            from apps.lookahead.models import Activity
            a = Activity.objects.filter(project=self.imr, status="No Issue").first()
            self.client.force_authenticate(User.objects.get(email="project.manager.imr@aicc.example"))
            r = self.client.post(f"/api/projects/{self.imr.pk}/activities/bulk/", {"action": "confirm", "ids": [a.pk]}, format="json")
            self.assertEqual(r.status_code, 200)
            self.assertEqual(perf.revision(), rev + 1)
            # someone without access never gets the cached answer
            outsider = User.objects.create(username="out@aicc.example", email="out@aicc.example", full_name="Outsider")
            self.client.force_authenticate(outsider)
            self.assertEqual(self.client.get(url).status_code, 403)


class BuiltInTextsFitTheirFields(unittest.TestCase):
    """6.21.1: built-in role and lookup texts are written by migrations on a fresh database — each must fit its column,
    or PostgreSQL refuses it ("value too long for type character varying") and the container cannot start."""

    def test_role_texts_fit(self):
        from apps.accounts.models import Role
        from apps.accounts.roles import BUILTIN
        lim = {f: Role._meta.get_field(f).max_length for f in ("code", "name", "scope", "description")}
        for code, name, scope, desc, _ in BUILTIN:
            for f, v in (("code", code), ("name", name), ("scope", scope), ("description", desc)):
                self.assertLessEqual(len(v), lim[f], f"{code}.{f} is {len(v)} characters; the column holds {lim[f]}")

    def test_lookup_texts_fit(self):
        from apps.core.lookups import DEFAULTS
        from apps.core.models import LookupValue
        lv, ld = LookupValue._meta.get_field("value").max_length, LookupValue._meta.get_field("description").max_length
        for key, rows in DEFAULTS.items():
            for v, d, _ in rows:
                self.assertLessEqual(len(v), lv, f"{key}: {v}")
                self.assertLessEqual(len(d or ""), ld, f"{key}: {v} description")
