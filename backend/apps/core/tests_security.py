"""Security and governance tests (OWASP Top 10) added in v5.0: project scope isolation, audit trail integrity and access,
forced password change, hostile Excel files and export safety. They need no Excel data. Run: python manage.py test apps.core"""
import io
import os
import zipfile

os.environ.setdefault("DEMO_PASSWORD", "IPCM@2026")   # test accounts only

from django.core.management import call_command   # noqa: E402
from openpyxl import Workbook, load_workbook   # noqa: E402
from rest_framework.test import APITestCase   # noqa: E402

from apps.accounts.models import ProjectMembership, User   # noqa: E402
from apps.core.models import AuditLog, Project   # noqa: E402
from apps.core.services import audit, verify_chain   # noqa: E402

PW = "IPCM@2026"


class GovernanceTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)
        cls.imr = Project.objects.get(code="IMR")
        cls.other = Project.objects.create(code="OTH", name="Other project")   # test-only project, nobody from IMR on it
        cls.outsider = User.objects.create(email="outsider@aicc.example", username="outsider@aicc.example", full_name="Outside PD")
        cls.outsider.set_password(PW)
        cls.outsider.save()
        ProjectMembership.objects.create(project=cls.other, user=cls.outsider, role="PD")

    def setUp(self):
        from apps.lookahead.tests import relax_import_checks
        relax_import_checks()
        from django.core.cache import cache
        cache.clear()

    def login(self, email, pw=PW):
        r = self.client.post("/api/auth/login/", {"email": email, "password": pw}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {r.data['access']}")
        return r

    # ---- A01 broken access control: the project scope never leaks other projects ---------------------------------
    def test_scope_parameter_cannot_reach_a_project_the_user_is_not_on(self):
        self.login("project.director.imr@aicc.example")
        for url in ("/api/portfolio/", "/api/inbox/", "/api/alerts/"):
            r = self.client.get(url, {"project": "OTH"})
            self.assertEqual(r.status_code, 200)
            self.assertNotIn("OTH", str(r.data), url)
        r = self.client.get("/api/portfolio/", {"project": "IMR"})
        self.assertEqual([p["code"] for p in r.data["projects"]], ["IMR"])
        self.assertEqual(self.client.get(f"/api/projects/{self.other.pk}/activities/").status_code, 403)

    def test_scope_all_lists_only_accessible_projects(self):
        self.login("outsider@aicc.example")
        r = self.client.get("/api/portfolio/", {"project": "ALL"})
        self.assertEqual([p["code"] for p in r.data["projects"]], ["OTH"])

    # ---- A09 / A08: audit trail ----------------------------------------------------------------------------------
    def test_audit_entries_are_sealed_append_only_and_tamper_evident(self):
        e1 = audit(self.imr, None, "", "project", self.imr.pk, "Test entry one")
        e2 = audit(self.imr, None, "", "project", self.imr.pk, "Test entry two")
        self.assertEqual(e2.prev_hash, e1.hash)
        self.assertTrue(verify_chain()["ok"])
        with self.assertRaises(PermissionError):
            e1.note = "changed"
            e1.save()
        with self.assertRaises(PermissionError):
            e1.delete()
        AuditLog.objects.filter(pk=e1.pk).update(note="tampered")   # what a direct database edit would do
        r = verify_chain()
        self.assertFalse(r["ok"])
        self.assertEqual(r["first_bad"]["id"], e1.pk)

    def test_sign_in_failures_and_successes_are_in_the_audit_trail_with_ip(self):
        self.client.post("/api/auth/login/", {"email": "project.director.imr@aicc.example", "password": "wrong"}, format="json")
        self.login("project.director.imr@aicc.example")
        acts = list(AuditLog.objects.filter(entity="auth").values_list("action", flat=True))
        self.assertTrue(any("fail" in a for a in acts), acts)
        self.assertTrue(any("success" in a or "login" in a for a in acts), acts)
        self.assertTrue(AuditLog.objects.filter(entity="auth").exclude(ip=None).exists())

    def test_audit_trail_access_rules(self):
        audit(self.other, None, "", "project", self.other.pk, "Other project event")
        audit(self.imr, None, "", "project", self.imr.pk, "IMR event")
        self.login("engineering.coordinator.imr@aicc.example")   # not PD / PCM
        self.assertEqual(self.client.get("/api/audit/").status_code, 403)
        self.login("project.director.imr@aicc.example")
        r = self.client.get("/api/audit/", {"page_size": 200})
        self.assertEqual(r.status_code, 200)
        codes = {x["project"] for x in r.data["results"]}
        self.assertIn("IMR", codes)
        self.assertNotIn("OTH", codes)
        self.assertFalse(any(x["entity"] == "auth" for x in r.data["results"]))   # account events are for administrators
        self.assertEqual(self.client.post("/api/audit/verify/").status_code, 403)
        self.login("system.administrator@aicc.example")
        self.assertEqual(self.client.post("/api/audit/verify/").status_code, 200)

    def test_project_deletion_is_audited_and_the_history_survives(self):
        p = Project.objects.create(code="TMP", name="Temporary")
        audit(p, None, "", "project", p.pk, "Created for the test")
        self.login("system.administrator@aicc.example")
        self.assertEqual(self.client.delete(f"/api/projects/{p.pk}/").status_code, 204)
        self.assertTrue(AuditLog.objects.filter(project_code="TMP", action="Created for the test").exists())
        self.assertTrue(AuditLog.objects.filter(action="Project TMP deleted").exists())

    def test_audit_export_neutralises_formulas(self):
        audit(self.imr, None, "", "project", self.imr.pk, "Export check", note="=HYPERLINK(\"http://x\")")
        self.login("system.administrator@aicc.example")
        r = self.client.get("/api/reports/audit.xlsx", {"q": "Export check"})
        self.assertEqual(r.status_code, 200)
        ws = load_workbook(io.BytesIO(r.content)).active
        notes = [ws.cell(row=i, column=9).value for i in range(2, ws.max_row + 1)]
        self.assertTrue(notes and all(not str(n or "").startswith("=") for n in notes), notes)

    # ---- A07: a password set by an administrator must be changed first ---------------------------------------------
    def test_admin_set_password_forces_a_change_before_anything_else(self):
        self.login("system.administrator@aicc.example")
        r = self.client.post("/api/users/", {"email": "new.person@aicc.example", "full_name": "New Person", "password": "Temporary#Pass2026"}, format="json")
        self.assertIn(r.status_code, (200, 201), r.data)
        self.client.credentials()
        self.login("new.person@aicc.example", "Temporary#Pass2026")
        r = self.client.get("/api/projects/")
        self.assertEqual(r.status_code, 403)
        self.assertIn("password", str(r.data).lower())
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 200)
        r = self.client.post("/api/auth/change-password/", {"current": "Temporary#Pass2026", "new": "MyOwn#Secret2026"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {r.data['access']}")
        self.assertEqual(self.client.get("/api/projects/").status_code, 200)

    # ---- A05 / A08: hostile Excel files ----------------------------------------------------------------------------
    def _xlsx_with_workbook_xml(self, transform):
        wb = Workbook()
        wb.active.append(["Activity ID", "Activity Name", "Readiness Status"])
        b = io.BytesIO()
        wb.save(b)
        src, out = zipfile.ZipFile(io.BytesIO(b.getvalue())), io.BytesIO()
        with zipfile.ZipFile(out, "w") as z:
            for n in src.namelist():
                data = src.read(n)
                z.writestr(n, transform(data) if n == "xl/workbook.xml" else data)
        out.seek(0)
        out.name = "hostile.xlsx"
        return out

    def test_xml_entity_attack_in_a_workbook_is_refused_safely(self):
        bomb = (b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;&a;&a;">'
                b'<!ENTITY c "&b;&b;&b;&b;&b;&b;&b;&b;&b;&b;">]>')
        f = self._xlsx_with_workbook_xml(lambda d: bomb + (d.split(b"?>", 1)[1] if b"?>" in d else d))
        self.login("project.director.imr@aicc.example")
        r = self.client.post(f"/api/projects/{self.imr.pk}/imports/", {"file": f, "kind": "4m", "preview": "1", "period": "2026-02-01"}, format="multipart")
        self.assertIn(r.status_code, (400, 422), getattr(r, "data", r.content[:200]))

    def test_non_excel_upload_is_rejected(self):
        self.login("project.director.imr@aicc.example")
        f = io.BytesIO(b"<html><script>alert(1)</script></html>")
        f.name = "plan.xlsx"
        r = self.client.post(f"/api/projects/{self.imr.pk}/imports/", {"file": f, "kind": "4m", "preview": "1"}, format="multipart")
        self.assertEqual(r.status_code, 400)

    # ---- data quality profile ----------------------------------------------------------------------------------------
    def test_file_check_reports_score_completeness_and_misspelt_headers(self):
        wb = Workbook()
        ws = wb.active
        ws.append(["Activity ID", "Activity Name", "Start", "Finish", "Readiness Status", "Major WBS", "Readines Statuss", "Notes"])
        ws.append(["Q-1", "One", "2026-02-01", "2026-02-05", "No Issue", "Roads", "x", "y"])   # test-only rows
        ws.append(["Q-2", "Two", "2026-02-01", None, "No Issue", "ROADS ", "x", "y"])
        b = io.BytesIO()
        wb.save(b)
        b.seek(0)
        b.name = "q.xlsx"
        self.login("project.director.imr@aicc.example")
        r = self.client.post(f"/api/projects/{self.imr.pk}/imports/", {"file": b, "kind": "4m", "preview": "1", "period": "2026-02-01", "schedule": "int"}, format="multipart")
        self.assertEqual(r.status_code, 200, r.data)
        q = r.data["quality"]
        self.assertEqual(q["score"], 50)   # one of two rows has an error (Finish is required)
        fin = next(c for c in q["completeness"] if c["field"] == "finish")
        self.assertEqual(fin["pct"], 50)
        self.assertTrue(any(v["field"] == "wbs_major" for v in q["variants"]), q["variants"])   # “Roads” vs “ROADS ”
        un = {c["header"]: c["suggest"] for c in r.data["unrecognised_columns"]}
        self.assertIn("Notes", un)
        self.assertIn("Readines Statuss", un)
