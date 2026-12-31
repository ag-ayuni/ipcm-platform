"""Agreed import templates — the exact column structure of Al-Ayuni's files: master schedule, 4-week and 4-month look-ahead.

IPCM takes data only from these Excel files or from manual entry; it does not connect to other systems.
"""
import io

from django.http import HttpResponse
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from rest_framework.decorators import api_view
from rest_framework.exceptions import NotFound

from apps.lookahead.models import CONSTRAINT_COLUMNS

from . import datarules as dr

HEAD = PatternFill("solid", fgColor="1F3A5F")
OPT = PatternFill("solid", fgColor="E8EEF6")
WHITE = Font(bold=True, color="FFFFFF")

# look-ahead layout: every constraint is followed by its own remarks and action date (6.6: no general Remarks / Action Date)
LA_HEAD = ["Major Wbs", "Sub-Wbs", "Activity ID", "Activity Name", "Budgeted Total Cost", "Start", "Finish", "Critical", "Activity Status", "Readiness Status",
           *[h for _, l, _ in CONSTRAINT_COLUMNS for h in (l, f"Remarks for {l}", f"Action date for {l}")]]
LA_OPTIONAL = {h for _, l, _ in CONSTRAINT_COLUMNS for h in (f"Remarks for {l}", f"Action date for {l}")}

TEMPLATES = {
    "ms": {
        "file": "IPCM_Template_Master_Schedule.xlsx", "title": "Master schedule (P6 export) — the baseline reference",
        "sheets": [("Master", ["Major Wbs", "Sub-Wbs", "Activity ID", "Activity Name", "Budgeted Total Cost", "Start", "Finish", "Critical", "Activity Status"], set())],
        "notes": [
            "One row per activity, header on row 2, first column empty — as in the project file. Dates may carry P6’s “ A” marker for actual dates.",
            "Major Wbs = Work Category, Sub-Wbs = Work Package (e.g. CONSTRUCTION / Infra). Critical: total float; critical when at or below the critical float limit in System settings (2 days).",
            "Activity Status: Not Started, In Progress or Completed. The first master schedule imported becomes the baseline; the PD can set another version as baseline.",
        ],
    },
    "4w": {
        "file": "IPCM_Template_4_Weeks_Look_Ahead.xlsx", "title": "4-week look-ahead — imported every week",
        "sheets": [("4 Weeks Look Ahead", LA_HEAD, LA_OPTIONAL)],
        "notes": [
            "One row per activity in the 4 weeks, header on row 2 starting in column A. Readiness Status: No Issue, Controlled or Uncontrolled.",
            "Every constraint (Subcontractor (Procurement) … Contractual & Commercial) is TRUE when the constraint applies, followed by its own “Remarks for …” and “Action date for …”.",
            "Constraints Management lists the activities under each constraint, each with that constraint's own remarks and action date. A general “Remarks” / “Action Date” column, if the file has one, is not read.",
            "Each week is a separate version (choose the week at import). Importing the same week again adds a revision; earlier versions are kept for comparison.",
        ],
    },
    "4m": {
        "file": "IPCM_Template_4_Months_Look_Ahead.xlsx", "title": "4-month look-ahead — imported every month",
        "sheets": [("4 Months Look Ahead", LA_HEAD, LA_OPTIONAL)],
        "notes": [
            "Same columns as the 4-week look-ahead, for the activities of the next 4 months, header on row 2 starting in column A.",
            "Every constraint is TRUE when the constraint applies, followed by its own “Remarks for …” and “Action date for …”.",
            "Enter the data date on the import screen: every “Action date for …” in the file must be on or after it.",
            "Each month is a separate version (choose the month at import). Importing the same month again adds a revision; earlier versions are kept.",
        ],
    },
}


@api_view(["GET"])
def template(request, kind):
    t = TEMPLATES.get(kind)
    if not t:
        raise NotFound("Unknown template")
    wb = Workbook()
    wb.remove(wb.active)
    for name, headers, optional in t["sheets"]:
        ws = wb.create_sheet(name)
        row = 2
        first = 2 if name == "Master" else 1
        for j, h in enumerate(headers, first):
            c = ws.cell(row=row, column=j, value=h)
            c.fill, c.font = (OPT, Font(bold=True, color="1F3A5F")) if h in optional else (HEAD, WHITE)
            c.alignment = Alignment(wrap_text=True, vertical="center")
            ws.column_dimensions[c.column_letter].width = max(12, min(34, len(h) + 4))
        ws.freeze_panes = ws.cell(row=row + 1, column=1)
    info = wb.create_sheet("Instructions", 0)
    info["A1"], info["A1"].font = f"IPCM import template — {t['title']}", Font(bold=True, size=14)
    info["A2"] = "Keep the sheet names and header texts. Light-blue headers are optional or calculated; dark headers are read by the import."
    for i, n in enumerate(t["notes"], 4):
        info.cell(row=i, column=1, value=n)
    info.cell(row=len(t["notes"]) + 5, column=1, value="Required and optional fields are set by the administrator in Import & data rules.").font = Font(italic=True)
    info.column_dimensions["A"].width = 140
    buf = io.BytesIO()
    wb.save(buf)
    r = HttpResponse(buf.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    r["Content-Disposition"] = f'attachment; filename="{t["file"]}"'
    return r
