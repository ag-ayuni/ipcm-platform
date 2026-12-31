"""Standard Excel reports. Every report is generated on request from approved data and stamped with who/when."""
import io

from django.http import HttpResponse
from django.utils import timezone
from django.shortcuts import get_object_or_404
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from rest_framework.decorators import api_view

from apps.core.access import accessible_projects, scoped_projects, is_portfolio, project_and_role, scope, constraint_q, sched_q, shown, shown_schedules
from apps.core.excel import write_table
from apps.core.models import AuditLog, LookupList
from apps.core.views import project_stats
from apps.lookahead import services as la
from apps.lookahead.models import CKEYS, CLABEL, HORIZONS, MANUAL_FIELDS, Activity

TITLE = Font(bold=True, size=14)
SUB = Font(italic=True, color="555555")
FILLS = {"No Issue": "D9F2E4", "Controlled": "FFF0C2", "Uncontrolled": "FAD4D4", "Not set": "E5E7EB"}

SCHEDULE = {"int": "Internal", "ext": "External"}


def _xlsx(wb, name):
    buf = io.BytesIO()
    wb.save(buf)
    r = HttpResponse(buf.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    r["Content-Disposition"] = f'attachment; filename="{name}"'
    return r


def _stamp(ws, title, project, user, row=1):
    ws.cell(row=row, column=1, value=title).font = TITLE
    ws.cell(row=row + 1, column=1, value=f"{project.code} · {project.name}" if project else "Portfolio").font = SUB
    ws.cell(row=row + 2, column=1, value=f"Generated {timezone.localtime():%d %b %Y %H:%M} by {user.full_name} — approved values only").font = SUB
    return row + 4


def _iso(v):
    import datetime as _dt
    return _dt.date.fromisoformat(v) if v else None


def _plan_activities_sheet(wb, project, horizon, version=None):
    """The activities of the look-ahead (current or chosen version) with readiness and the constraints."""
    ws = wb.create_sheet("Activities")
    head = ["Work Category", "Work Package", "Activity ID", "Activity Name", "Budgeted Total Cost", "Start", "Finish", "Critical", "Activity Status", "Readiness Status",
            *[x for k in CKEYS for x in (CLABEL[k], f"Remarks for {CLABEL[k]}", f"Action date for {CLABEL[k]}")], "Data issue"]
    both = True   # v4.6.1: the schedule is always shown
    head += ["Schedule"] if both else []
    rows = []
    if version:
        v = project.plan_versions.filter(sched_q(project)).get(pk=version)
        for l in v.lines.all():
            rows.append([l.wbs_major, l.wbs_sub, l.activity_id, l.name, l.budget, l.start, l.finish, l.critical_value, l.activity_status, l.status,
                         *[x for k in CKEYS for x in ("✓" if k in l.flags else "", (l.columns or {}).get(k, {}).get("remarks", ""), _iso((l.columns or {}).get(k, {}).get("date")))],
                         "No Issue with constraints selected" if la.data_issue(l.status, l.flags) else ""] + ([SCHEDULE[v.schedule]] if both else []))
    else:
        for a in shown(project, Activity).filter(**{la.IN[horizon]: True}):
            ch = a.checked()
            rows.append([a.wbs_major, a.wbs_sub, a.activity_id, a.name, a.budget, a.start, a.finish, a.critical_value, a.activity_status, a.status,
                         *[x for k in CKEYS for x in ("✓" if getattr(a, f"c_{k}") else "", getattr(a, f"r_{k}"), getattr(a, f"d_{k}"))],
                         "No Issue with constraints selected" if la.data_issue(a.status, ch) else ""] + ([SCHEDULE[a.schedule]] if both else []))
    write_table(ws, head, rows, 1, {0: 18, 1: 18, 2: 22, 3: 55}, date_cols=(5, 6, *[12 + 3 * i for i in range(len(CKEYS))]), money_cols=(4,))


def _summary_sheet(wb, project, user, horizon, version=None):
    s = la.summarize(project, horizon, version_id=version)
    ws = wb.create_sheet(f"{ {'v4w': '4W', 'v4m': '4M'}[horizon]} Summary")
    r = _stamp(ws, f"{HORIZONS[horizon].title()} look-ahead summary", project, user)
    ws.cell(row=r, column=1, value=s["headline"]).font = Font(bold=True)
    if s["window"]:
        src = s["version"] or s["current"]
        ws.cell(row=r + 1, column=1, value=f"{src['label'] if src else ''} · window {s['window']['from']} to {s['window']['to']} · value: {s['lineage']['value_field']}")
    r += 3
    rows = [[k, v["value"], v["share"], v["count"]] for k, v in sorted(s["by_status"].items(), key=lambda x: ["No Issue", "Controlled", "Uncontrolled", "Not set"].index(x[0]) if x[0] in FILLS else 9)]
    rows.append(["Total", s["total"], 1, s["activities"]])
    write_table(ws, ["Readiness", "Value (SAR)", "Share", "Activities"], rows, r, {0: 22, 1: 18}, money_cols=(1,))
    for i in range(len(rows)):
        ws.cell(row=r + 1 + i, column=3).number_format = "0%"
        if rows[i][0] in FILLS:
            ws.cell(row=r + 1 + i, column=1).fill = PatternFill("solid", fgColor=FILLS[rows[i][0]])
    r += len(rows) + 3
    ws.cell(row=r - 1, column=1, value="Constraints — actions").font = Font(bold=True)
    ca = [[c["name"], c["party"], c["activities"], c["controlled"], c["uncontrolled"], c["with_date"], c["without_date"], c["overdue"], c["next_due"], c["critical"]] for c in s["column_actions"]]
    write_table(ws, ["Constraint", "Party", "Activities", "Controlled", "Uncontrolled", "Action date set", "No action date", "Action date passed", "Next action date", "Critical"],
                ca, r, {0: 36, 1: 22}, date_cols=(8,))
    r += len(ca) + 3
    ws.cell(row=r - 1, column=1, value=f"Critical activities not ready ({s['critical_at_risk_count']})").font = Font(bold=True)
    cr = [[x["activity_id"], x["name"], x["status"], x["activity_status"], x["start"], x["finish"], x["critical_value"], ", ".join(x["columns"]), x["due"]] for x in s["critical_at_risk"]]
    write_table(ws, ["Activity ID", "Activity Name", "Readiness", "Activity status", "Start", "Finish", "Critical", "Constraints", "Earliest action date"], cr, r, {0: 22, 1: 50}, date_cols=(4, 5, 8))
    r += len(cr) + 3
    ws.cell(row=r - 1, column=1, value="Constraints — Controlled and Uncontrolled activities").font = Font(bold=True)
    cc = [[c["name"], c["party"], c["Controlled"]["count"], c["Controlled"]["value"], c["Uncontrolled"]["count"], c["Uncontrolled"]["value"]] for c in s["columns"]]
    write_table(ws, ["Constraint", "Party", "Controlled", "Controlled value", "Uncontrolled", "Uncontrolled value"], cc, r, {0: 36, 1: 22}, money_cols=(3, 5))


@api_view(["GET"])
def lookahead_report(request, project_id):
    project, role = project_and_role(request, project_id)
    wb = Workbook()
    ws = wb.active
    ws.title = "Register"
    r = _stamp(ws, "Master schedule", project, request.user)
    cases = {}
    for c in project.cases.filter(sched_q(project)).prefetch_related("activities"):
        for a in c.activities.all():
            cases[a.pk] = c
    both = True   # v4.6.1: the schedule is always shown
    head = (["Work Category", "Work Package", "Activity ID", "Activity Name", "Budgeted Total Cost", "Start", "Finish", "Critical", "Activity Status"]
            + (["Project"] if is_portfolio(project) else []) + (["Schedule"] if both else []))
    rows = []
    for a in shown(project, Activity).filter(in_master=True):
        rows.append([a.wbs_major, a.wbs_sub, a.activity_id, a.name, a.budget, f"{a.start:%d-%b-%Y} A" if a.start and a.start_actual else a.start,
                     f"{a.finish:%d-%b-%Y} A" if a.finish and a.finish_actual else a.finish, a.critical_value, a.activity_status]
                    + ([project.codes.get(a.project_id, "")] if is_portfolio(project) else []) + ([SCHEDULE[a.schedule]] if both else []))
    dcols = (5, 6)
    write_table(ws, head, rows, r, {0: 18, 1: 18, 2: 22, 3: 55}, date_cols=dcols, money_cols=(4,))
    for hz in HORIZONS:
        _summary_sheet(wb, project, request.user, hz)
    lg = wb.create_sheet("Approval log")
    logs = AuditLog.objects.filter(**scope(project), entity="activity").select_related("user")[:5000]
    write_table(lg, ["When", "User", "Role", "Action", "Changes", "Note"],
                [[timezone.localtime(x.created_at).replace(tzinfo=None), x.user.full_name if x.user else "", x.role, x.action,
                  "; ".join(f"{c.get('label', c.get('field'))}: {c.get('from')} → {c.get('to')}" for c in x.changes), x.note] for x in logs], 1, {4: 60, 5: 40})
    return _xlsx(wb, f"IPCM_{project.code}_lookahead_{timezone.localdate():%Y%m%d}.xlsx")


@api_view(["GET"])
def summary_report(request, project_id):
    project, role = project_and_role(request, project_id)
    wb = Workbook()
    wb.remove(wb.active)
    hz = request.query_params.get("horizon", "v4m")
    _summary_sheet(wb, project, request.user, hz, request.query_params.get("version") or None)
    _plan_activities_sheet(wb, project, hz, request.query_params.get("version") or None)
    return _xlsx(wb, f"IPCM_{project.code}_{hz}_summary_{timezone.localdate():%Y%m%d}.xlsx")


@api_view(["GET"])
def acceptance_report(request, project_id):
    project, role = project_and_role(request, project_id)
    wb = Workbook()
    ws = wb.active
    ws.title = "Cases"
    r = _stamp(ws, "Uncontrolled works acceptance", project, request.user)
    cs = list(project.cases.filter(sched_q(project)).prefetch_related("events__user", "activities"))
    write_table(ws, ["Case", "Responsible party", "Horizon", "Activities", "Value submitted", "Savings agreed", "Value to accept", "Risk", "Status", "Submitted"],
                [[c.number, c.party, HORIZONS[c.horizon], c.activities.count(), c.value, c.savings, c.value_to_accept, c.risk, la.case_label(c),
                  timezone.localtime(c.created_at).replace(tzinfo=None)] for c in cs], r, {1: 24, 8: 50}, money_cols=(4, 5, 6))
    ev = wb.create_sheet("Decisions")
    write_table(ev, ["Case", "When", "User", "Role", "Action", "Comment", "Target", "Saving"],
                [[c.number, timezone.localtime(e.created_at).replace(tzinfo=None), e.user.full_name if e.user else "", e.role, e.action, e.note, e.target, e.saving]
                 for c in cs for e in c.events.all()], 1, {5: 60}, money_cols=(6, 7))
    return _xlsx(wb, f"IPCM_{project.code}_acceptance_{timezone.localdate():%Y%m%d}.xlsx")


@api_view(["GET"])
def portfolio_report(request):
    wb = Workbook()
    ws = wb.active
    ws.title = "Portfolio"
    r = _stamp(ws, "Portfolio look-ahead and controls", None, request.user)
    rows = []
    for p in scoped_projects(request):
        s = project_stats(p)
        rows.append([p.code, p.name, s["activities"], s["v4w"], s["v4m"], s["uncontrolled_4m"], s["uncontrolled_4m"] / s["v4m"] if s["v4m"] else 0,
                     s["cases_open"], s["cases_done"], s["c_open"], s["c_overdue"], s["c_critical"]])
    write_table(ws, ["Code", "Project", "Activities", "4W value", "4M value", "Uncontrolled 4M", "Uncontrolled %", "Cases open", "Cases accepted",
                     "Constraints open", "Constraints overdue", "Critical constraints"], rows, r, {1: 40}, money_cols=(3, 4, 5))
    for i in range(len(rows)):
        for c in (7,):
            ws.cell(row=r + 1 + i, column=c).number_format = "0%"
    lk = wb.create_sheet("Lookups")
    write_table(lk, ["List", "Value", "Description", "Classification", "Active"],
                [[l.label, v.value, v.description, v.classification, "Yes" if v.is_active else "No"] for l in LookupList.objects.prefetch_related("values") for v in l.values.all()], 1, {0: 26, 1: 30, 2: 50})
    return _xlsx(wb, f"IPCM_portfolio_{timezone.localdate():%Y%m%d}.xlsx")


def _compare_book(title, project, user, d, key, numbers):
    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    r = _stamp(ws, title, project, user)
    ws.cell(row=r, column=1, value=f"From: {d['a']['label']}   →   To: {d['b']['label']}").font = Font(bold=True)
    r += 2
    write_table(ws, ["Measure", "From", "To", "Difference"], [[m, x, y, (y - x) if isinstance(x, (int, float)) and isinstance(y, (int, float)) else ""]
                                                            for m, x, y in numbers], r, {0: 48}, money_cols=())
    c = d["counts"]
    r2 = r + len(numbers) + 3
    write_table(ws, ["Change", "Count"], [["In both versions", d["common"]], ["Added", c.get("added", 0)], ["No longer listed", c.get("removed", 0)],
                                         ["Changed", c.get("changed", 0)]] + [[f"{m['from']} → {m['to']}", m["n"]] for m in d["moves"]], r2, {0: 48})
    ws2 = wb.create_sheet("Differences")
    write_table(ws2, ["Code" if key == "code" else "Activity ID", "Name", "Change", "Field", "From", "To"],
                [[x[key], x["name"], {"added": "Added", "removed": "No longer listed", "changed": "Changed"}[x["change"]], y["label"], y["from"], y["to"]]
                 for x in d["rows"] for y in (x["diffs"] or [{"label": "", "from": x["a"]["status"] or "", "to": x["b"]["status"] or ""}])],
                1, {1: 50, 4: 30, 5: 30})
    return wb


@api_view(["GET"])
def plan_compare_xlsx(request, project_id):
    from apps.lookahead.models import PlanVersion
    from apps.lookahead import services as ls
    project, role = project_and_role(request, project_id)
    a = get_object_or_404(PlanVersion, project=project, pk=request.query_params.get("a"))
    b = get_object_or_404(PlanVersion, project=project, pk=request.query_params.get("b"))
    d = ls.compare(a, b)
    A, B = d["a"], d["b"]
    st = sorted(set(A["by_status"]) | set(B["by_status"]))
    numbers = [["Activities", A["activities"], B["activities"]], ["Budget", A["budget"], B["budget"]], ["Critical (in the file)", A["critical"], B["critical"]]]
    numbers += [[f"{s} — activities", A["by_status"].get(s, {}).get("count", 0), B["by_status"].get(s, {}).get("count", 0)] for s in st]
    numbers += [[f"{s} — value", A["by_status"].get(s, {}).get("value", 0), B["by_status"].get(s, {}).get("value", 0)] for s in st]
    numbers += [[f"Constraint ticked: {k}", A["flags"].get(k, 0), B["flags"].get(k, 0)] for k in A["flags"]]
    numbers += [["Controlled / Uncontrolled with remarks", A.get("cu_remarks", 0), B.get("cu_remarks", 0)],
                ["Controlled / Uncontrolled with action date", A.get("cu_action_date", 0), B.get("cu_action_date", 0)]]
    for r in d["rows"]:
        r["name"] = r.get("name", "")
    wb = _compare_book(f"Comparison — {A['label']} → {B['label']}", project, request.user, d, "activity_id", numbers)
    pva = d.get("pva") and ls.plan_vs_actual(a, b, limit_rows=100000)
    if pva:
        _pva_sheet(wb, project, request.user, pva)
    return _xlsx(wb, f"IPCM_{project.code}_compare_{A['period']}_{B['period']}.xlsx")


def _iso(v):
    import datetime as _dt
    return _dt.date.fromisoformat(v) if v else None


def _pva_sheet(wb, project, user, d):
    """Actual vs planned: the earlier file's planned starts / finishes up to the later file's data date, and what the later file reports."""
    ws = wb.create_sheet("Actual vs planned")
    r = _stamp(ws, f"Actual vs planned — {d['from']['label']} → {d['to']['label']}", project, user)
    ws.cell(row=r, column=1, value=f"Planned {d['period_from']} to {d['period_to']} ({d['days']} days). Started = In Progress / Completed or an actual start; "
                                    "finished = Completed or an actual finish. Rates leave out activities the later file no longer lists.").font = SUB
    r += 2
    rows = []
    for k, l, w in (("start", "Planned starts", "started"), ("finish", "Planned finishes", "finished")):
        x = d[k]
        rows.append([l, x["planned"], x["done"], x["not_done"], x["not_listed"], x["rate"], x["planned_value"], x["done_value"], x["value_rate"]])
    write_table(ws, ["Measure", "Planned", "Achieved", "Not achieved", "Not in the later file", "Achieved %", "Planned value", "Achieved value", "Value achieved %"],
                rows, r, {0: 22}, money_cols=(6, 7))
    r += len(rows) + 3
    write_table(ws, ["Readiness when planned", "Planned starts", "Started", "Not started", "Not in the later file", "Started %"],
                [[x["readiness"], x["planned"], x["done"], x["not_done"], x["not_listed"], x["rate"]] for x in d["by_readiness"]], r)
    r += len(d["by_readiness"]) + 3
    ws.cell(row=r - 1, column=1, value=f"Started ahead of plan: {d['ahead']}").font = SUB
    wl = wb.create_sheet("Not achieved")
    write_table(wl, ["Activity ID", "Activity", "Planned", "Planned date", "Date now", "Slip (days)", "Readiness when planned", "Activity status now", "Critical now",
                     "Remarks when planned", "Budget"],
                [[x["activity_id"], x["name"], "start" if x["what"] == "start" else "finish", _iso(x["planned"]), _iso(x["now"]), x["slip"], x["readiness"], x["activity_status"],
                  "Yes" if x["critical"] else "", x["remarks"], x["budget"]] for x in d["late"]], 1, {1: 48, 9: 40}, date_cols=(3, 4), money_cols=(10,))


@api_view(["GET"])
def performance_xlsx(request, project_id):
    """Constraint clearance performance: every period, the selected period against the compared one, per responsible party and per action."""
    import datetime as _dt
    from apps.controls import services as cs
    project, role = project_and_role(request, project_id)
    d = cs.performance(project, request.query_params)
    per = "Month" if d["period"] == "month" else "Week"
    H = ["Due", "Cleared on time", "CRR %", "New", "Closed", "Closed late", "Net change", "Open at end", "Overdue at end", "Overdue %",
         "Avg age of open (d)", "Avg days to close", "Avg days late", "Activities released", "Amount released", "Activities held at end", "Amount held at end"]
    K = ["due", "removed_on_time", "crr", "new", "closed", "closed_late", "net", "open", "overdue", "overdue_pct", "avg_age", "avg_days_to_close", "avg_days_late",
         "lines_released", "v_released", "lines_held", "v_open"]
    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    r = _stamp(ws, "Constraint clearance performance — constraints of Constraints Management", project, request.user)
    ws.cell(row=r, column=1, value=f"CRR = constraints due in the period cleared on or before their required date ÷ constraints due · target {d['target']}%").font = SUB
    r += 2
    S, C = d["sel"], d["cmp"]
    write_table(ws, ["Measure", S["label"], C["label"], "Difference"],
                [[h, S[k], C[k], (S[k] - C[k]) if isinstance(S[k], (int, float)) and isinstance(C[k], (int, float)) else ""] for h, k in zip(H, K)], r, {0: 34, 1: 26, 2: 26})
    wp = wb.create_sheet(f"By {per.lower()}")
    write_table(wp, [f"{per} starting", f"{per} ending", *H], [[_dt.date.fromisoformat(w["start"]), _dt.date.fromisoformat(w["end"]), *[w[k] for k in K]] for w in d["periods"]],
                1, {}, date_cols=(0, 1), money_cols=(16, 18))
    for name, key in (("By responsible party", "parties"), ("By constraint", "constraints")):
        sh = wb.create_sheet(name)
        sh.cell(row=1, column=1, value=f"{S['label']} compared with {C['label']}").font = Font(bold=True)
        short = (("due", "Due"), ("removed_on_time", "Cleared on time"), ("crr", "CRR %"), ("closed", "Closed"), ("new", "New"), ("open", "Open at end"), ("overdue", "Overdue at end"),
                 ("lines_released", "Activities released"), ("v_released", "Amount released"))
        write_table(sh, ["Responsible party" if key == "parties" else "Constraint", "Constraints", *[f"{h} — {S['label']}" for _, h in short],
                         *[f"{h} — {C['label']}" for _, h in short], "CRR % since start", "Avg days to close since start"],
                    [[x["name"], x["total"], *[x["sel"][k] for k, _ in short], *[x["cmp"][k] for k, _ in short], x["overall_crr"], x["overall_days_to_close"]]
                     for x in d[key]], 3, {0: 50})
    return _xlsx(wb, f"IPCM_{project.code}_constraint_clearance_{S['start']}.xlsx")


@api_view(["GET"])
def management_xlsx(request, project_id):
    """Constraints Management — constraint → activities (each with the constraint's own remarks and action date)."""
    from apps.controls import services as cs
    project, role = project_and_role(request, project_id)
    d = cs.constraints_report(project, request.query_params)
    wb = Workbook()
    ws = wb.active
    ws.title = "Constraints"
    r = _stamp(ws, "Constraints Management — Constraint → Activities", project, request.user)
    t = d["totals"]
    ws.cell(row=r, column=1, value=f"{t['constraints']} constraints ({t['open_constraints']} open) · {t['activities']} activities · "
                                   f"status: {request.query_params.get('status', 'open') or 'all'}").font = Font(bold=True)
    r += 2
    D = _date_or_none
    K = d["constraints"]
    write_table(ws, ["Constraint ID", "Constraint", "Project", "Schedule", "Responsible party", "Status", "Required clearance", "Action date (first)", "Action date (last)",
                     "Without action date", "Activities", "Controlled", "Uncontrolled", "Critical", "Open", "Closed", "Overdue",
                     "Revenue amount 4W", "Revenue amount 4M", "Released amount 4W", "Released amount 4M"],
                [[k["number"], k["title"], k["project"], "Internal" if k["schedule"] == "int" else "External", k["owner_party"], "Open" if k["status"] == "open" else "Closed",
                  D(k["required_by"]), D(k["action_date"]), D(k["action_date_last"]), k["no_action_date"], k["n"], k["controlled"], k["uncontrolled"],
                  k["critical_n"], k["open"], k["closed"], k["overdue"], k["revenue_v4w"], k["revenue_v4m"], k["released_v4w"], k["released_v4m"]] for k in K],
                r, {1: 36, 4: 24}, date_cols=(6, 7, 8), money_cols=(17, 18, 19, 20))
    wsp = wb.create_sheet("By responsible party")
    order = sorted(K, key=lambda k: ((k["owner_party"] or "Not assigned") == "Not assigned", (k["owner_party"] or "Not assigned").casefold(), -k["v4m"]))
    write_table(wsp, ["Responsible party", "Constraint ID", "Constraint", "Status", "Required clearance", "Activities", "Open", "Overdue", "Amount held 4W", "Amount held 4M"],
                [[k["owner_party"] or "Not assigned", k["number"], k["title"], "Open" if k["status"] == "open" else "Closed",
                  D(k["required_by"]), k["n"], k["open"], k["overdue"], k["v4w"], k["v4m"]] for k in order],
                1, {0: 26, 2: 36}, date_cols=(4,), money_cols=(8, 9))
    ws2 = wb.create_sheet("Activities")
    write_table(ws2, ["Constraint ID", "Constraint", "Project", "Activity ID", "Activity name", "Readiness", "Remarks for the constraint", "Action date for the constraint", "Responsible party", "Start",
                      "Status", "Closed on", "Closed vs action date (days)", "How closed", "Evidence", "Days overdue", "Revenue amount 4W", "Revenue amount 4M",
                      "Released amount 4W", "Released amount 4M", "Critical"],
                [[k["number"], k["title"], x["project"], x["activity_id"], x["name"], x["readiness"], x["remarks"], D(x["action_date"]), k["owner_party"],
                  D(x["start"]), "Open" if x["line_status"] == "open" else "Closed", D(x["closed_on"]),
                  "" if x["closed_vs_plan"] is None else x["closed_vs_plan"], x["closed_how_label"], x["evidence"],
                  x["days_overdue"] or "", x["revenue_v4w"], x["revenue_v4m"], x["released_v4w"], x["released_v4m"], "Yes" if x["critical"] else ""]
                 for k in K for x in k["lines"]], 1, {1: 30, 4: 50, 6: 50, 14: 40},
                date_cols=(7, 9, 11), money_cols=(16, 17, 18, 19))
    return _xlsx(wb, f"IPCM_{project.code}_constraints_management_{timezone.localdate():%Y%m%d}.xlsx")


def _date_or_none(v):
    import datetime as _dt
    return _dt.date.fromisoformat(v) if v else None


@api_view(["GET"])
def constraints_report(request, project_id):
    from apps.controls import services as cs
    from apps.controls.models import Constraint
    project, role = project_and_role(request, project_id)
    wb = Workbook()
    ws = wb.active
    ws.title = "Constraint register"
    r = _stamp(ws, "Constraint register — integrated project controls", project, request.user)
    k = cs.kpis(project)
    ws.cell(row=r, column=1, value=(f"Open {k['open']} · overdue {k['overdue']} · critical {k['critical_open']} · closed {k['closed']} · "
                                    f"clearance rate {k['clearance_rate'] if k['clearance_rate'] is not None else '–'}% · average age {k['avg_age_open'] or '–'} days")).font = Font(bold=True)
    r += 2
    from django.db.models import Count, Q, Sum
    qs = (Constraint.objects.filter(**scope(project)).filter(constraint_q(project)).select_related("project", "owner_user", "verified_by")
          .annotate(n_open=Count("lines", filter=Q(lines__status="open")), n_closed=Count("lines", filter=Q(lines__status="closed")),
                    rel4w=Sum("lines__released_v4w"), rel4m=Sum("lines__released_v4m")))
    t = timezone.localdate()
    from apps.controls.services import ctype
    rows = [[c.project.code, c.number, cs.column_label(c.column) if c.source == "register" else "Raised by the team", c.title, c.control, c.owner_party,
             c.owner_user.full_name if c.owner_user else "", c.n_open + c.n_closed, c.n_open, c.n_closed,
             c.date_identified, c.need_date, c.required_by, c.forecast_date, c.actual_date, dict(Constraint.STATUS)[c.status], c.priority,
             "Yes" if c.critical else "", dict(Constraint.ESCALATION)[c.escalation], (t - c.required_by).days if c.is_open and c.required_by and c.required_by < t else "",
             c.v4w, c.v4m, c.rel4w or 0, c.rel4m or 0, c.evidence, c.verified_by.full_name if c.verified_by else ""] for c in qs]
    write_table(ws, ["Project", "ID", "Constraint", "Constraint remarks", "Control", "Responsible party", "Accountable owner", "Activities", "Open", "Closed",
                     "Identified", "Needed by (work start)", "Required clearance", "Forecast", "Actual", "Status", "Priority", "Critical",
                     "Escalation", "Days overdue", "Held 4W", "Held 4M", "Released 4W", "Released 4M", "Evidence", "Verified by"], rows, r,
                {2: 30, 3: 50, 24: 40}, date_cols=(10, 11, 12, 13, 14), money_cols=(20, 21, 22, 23))
    ws2 = wb.create_sheet("By category")
    write_table(ws2, ["Category", "Open", "Overdue", "Closed", "Exposure 4W", "Exposure 4M"],
                [[g["name"], g["open"], g["overdue"], g["closed"], g["v4w"], g["v4m"]] for g in k["by_category"]], 1, {0: 26}, money_cols=(4, 5))
    ws3 = wb.create_sheet("By responsible party")
    write_table(ws3, ["Responsible party", "Open", "Overdue", "Closed", "Exposure 4W", "Exposure 4M"],
                [[g["name"], g["open"], g["overdue"], g["closed"], g["v4w"], g["v4m"]] for g in k["by_owner"]], 1, {0: 26}, money_cols=(4, 5))
    return _xlsx(wb, f"IPCM_{project.code}_constraints_{t:%Y%m%d}.xlsx")


@api_view(["GET"])
def audit_report(request):
    """Audit trail export (same filters as the screen), up to 50,000 entries."""
    from apps.core.views import audit_queryset, audit_row
    rows = [audit_row(a) for a in audit_queryset(request)[:50000]]
    wb = Workbook()
    ws = wb.active
    ws.title = "Audit trail"
    write_table(ws, ["Date & time", "User", "Role", "Project", "Area", "Record", "Action", "Changes (field: from → to)", "Note", "IP address"],
                [[timezone.localtime(r["at"]).strftime("%Y-%m-%d %H:%M:%S"), r["user"], r["role"], r["project"], r["entity_label"], r["entity_id"], r["action"],
                  "; ".join(f"{c.get('field')}: {c.get('from')} → {c.get('to')}" for c in (r["changes"] or []) if isinstance(c, dict))[:2000],
                  r["note"][:2000], r["ip"]] for r in rows], 1, {0: 20, 1: 24, 3: 9, 4: 18, 5: 14, 6: 34, 7: 60, 8: 40, 9: 15})
    from apps.core.services import audit as _audit
    _audit(None, request.user, "", "settings", "audit", "Audit trail exported", note=f"{len(rows)} entries")
    return _xlsx(wb, f"IPCM_audit_trail_{timezone.localdate():%Y%m%d}.xlsx")
