"""Planning business logic: master schedule and weekly / monthly look-ahead imports as versions, live 4W/4M summaries,
PCM→PD approval, uncontrolled-works acceptance."""
import datetime as dt
import re
from collections import Counter, defaultdict
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.core import datarules as dr
from apps.core.currency import money_m
from apps.core.datarules import bad_value
from apps.core.access import ROLE_LABELS, STEP_PERM, STEP_ROLE, can, is_portfolio, scope, sched_q, shown, shown_schedules
from apps.core.excel import best_sheet, hkey, map_columns, norm, to_date, to_dec, to_text
from apps.core.models import ImportBatch, SystemSetting
from apps.core.services import audit, ensure_lookup_values, global_users, global_with, notify, team, team_with

from .models import (CKEYS, CLABEL, CONSTRAINT_COLUMNS, COWNER, HORIZONS, IMPORTED_FIELDS, MANUAL_FIELDS, NI_FIELDS, AcceptanceCase, Activity,
                     CaseEvent, PlanLine, PlanVersion, clear_ni)

ZERO = Decimal("0")
# Columns of the master schedule and of the 4-week / 4-month look-ahead sheets (matched by header name).
MS_FIELDS = {
    "wbs_major": ("Work Category (Major WBS)", None, "text", ["major wbs", "work category"]),
    "wbs_sub": ("Work Package (Sub-WBS)", None, "text", ["sub-wbs", "sub wbs", "work package"]),
    "activity_id": ("Activity ID", None, "text", ["activity id", "activity code"]),
    "name": ("Activity Name", None, "text", ["activity name"]),
    "budget": ("Budgeted Total Cost", None, "money", ["budgeted total cost", "budgeted total"]),
    "start": ("Start", None, "date", ["start"]),
    "finish": ("Finish", None, "date", ["finish"]),
    "critical_value": ("Critical", None, "num", ["critical"]),
    "activity_status": ("Activity Status", None, "text", ["activity status"]),
}
LA_FIELDS = {
    **MS_FIELDS,
    "status": ("Readiness Status", None, "text", ["readiness status", "readiness"]),
    **{f"c_{k}": (l, None, "bool", [norm(l.split(" — ")[0])]) for k, l, _ in CONSTRAINT_COLUMNS},
    # 6.0 layout: each constraint is followed by its own remarks and action date
    **{f"r_{k}": (f"Remarks for {l}", None, "text", [f"remarks for {l}"]) for k, l, _ in CONSTRAINT_COLUMNS},
    **{f"d_{k}": (f"Action date for {l}", None, "date", [f"action date for {l}"]) for k, l, _ in CONSTRAINT_COLUMNS},
    # the general “Remarks” and “Action Date” columns at the end of the sheet are not read (6.6): each constraint has its own
}
TRUE = {"true", "yes", "y", "x", "1", "✓", "✔", "checked"}
READINESS = {"no issue": "No Issue", "controlled": "Controlled", "uncontrolled": "Uncontrolled"}
KIND_LABEL = dict(PlanVersion.KINDS)
IN = {"v4w": "in_4w", "v4m": "in_4m"}   # window membership flag per horizon


def _bool(v):
    return v is True or (not isinstance(v, bool) and v is not None and norm(v) in TRUE)


def _is_actual(v):
    """P6 marks actual dates with a trailing “A” (e.g. “20-Oct-2025 A”)."""
    return isinstance(v, str) and v.strip().rstrip("*").strip().endswith("A") and to_date(v) is not None


def parse_plan(wb, kind, sheet=None):
    """Read a master schedule (kind “ms”) or a 4-week / 4-month look-ahead sheet (“4w” / “4m”)."""
    spec = MS_FIELDS if kind == "ms" else LA_FIELDS
    # the sheet whose header row matches the most expected columns (any order, any row in the first 30, any sheet)
    sheet, rows, hr, col, checked, info = best_sheet(wb, LA_FIELDS, "activity_id", avoid="status" if kind == "ms" else None, prefer=sheet,
                                                     required=None if kind == "ms" else ["activity_id", "name", "status"])
    if hr < 0:
        hid = f" Hidden sheets were ignored: {', '.join(info['ignored_sheets'])} (System settings → Excel imports)." if info["ignored_sheets"] else ""
        raise ValidationError(f"No visible sheet has a header row with an “Activity ID” column (sheets checked: {', '.join(checked) or 'none'}).{hid}")
    col = {k: i for k, i in col.items() if k in spec}
    if "activity_id" not in col or "name" not in col:
        raise ValidationError(f"Sheet “{sheet}” needs at least “Activity ID” and “Activity Name” columns.")
    if kind != "ms" and "status" not in col:
        hid = " (hidden columns and sheets are ignored — see System settings → Excel imports)" if info["ignored_sheets"] or info["ignored_columns"] else ""
        raise ValidationError(f"This is not a look-ahead file: none of its visible sheets ({', '.join(checked)}) has a “Readiness Status” column{hid}. "
                              "If it is the master schedule, import it as the master schedule.")
    if kind != "ms" and not any(col["status"] < len(r) and r[col["status"]] not in (None, "") for r in rows[hr + 1:] if r):
        raise ValidationError(f"The “Readiness Status” column in sheet “{sheet}” is empty — this looks like the master schedule. "
                              "Import it as the master schedule, or fill in the readiness status.")
    rk = {hkey(a) for a in LA_FIELDS["status"][3]}
    rc = [i for i, c in enumerate(rows[hr]) if hkey(c) in rk]
    if kind == "ms" and rc and any(i < len(r) and r[i] not in (None, "") for r in rows[hr + 1:] for i in rc):
        raise ValidationError("This file has a “Readiness Status” column — it is a look-ahead sheet. Import it as a 4-week or 4-month look-ahead.")
    out = []
    for ri, r in enumerate(rows[hr + 1:], start=hr + 2):
        cell = {k: (r[i] if i < len(r) else None) for k, i in col.items()}
        if cell.get("activity_id") in (None, "") or str(cell["activity_id"]).strip() == "":
            continue
        o = {"_row": ri, "activity_id": to_text(cell["activity_id"]), "name": to_text(cell.get("name"))}
        bad = []
        for k, f in spec.items():
            if k in ("activity_id", "name"):
                continue
            v, t = cell.get(k), f[2]
            if t == "money":
                o[k] = to_dec(v)
            elif t == "num":
                o[k] = int(to_dec(v, 0)) if to_dec(v, 0) is not None else None
            elif t == "date":
                o[k] = to_date(v)
            elif t == "bool":
                o[k] = _bool(v)
            else:
                o[k] = to_text(v)
            if t in ("money", "num", "date") and bad_value("money" if t == "num" else t, v):
                bad.append(k)
        o["start_actual"], o["finish_actual"] = _is_actual(cell.get("start")), _is_actual(cell.get("finish"))
        if "status" in o:
            o["status"] = READINESS.get(norm(o["status"]), o["status"])
        if bad:
            o["_bad"], o["_raw"] = bad, {k: str(cell[k])[:40] for k in bad}
        out.append(o)
    # data date = earliest start of the activities not started yet (in progress / completed ones carry earlier, actual starts)
    has_st = any(o.get("activity_status") for o in out)
    not_started = [o["start"] for o in out if o.get("start") and not o["start_actual"]
                   and (o.get("activity_status") == "Not Started" if has_st else True)]
    return {"sheet": sheet, **info, "rows": out, "columns": set(col), "data_date": min(not_started) if not_started else None,
            "mapped": [spec[k][0] for k in spec if k in col], "missing": [spec[k][0] for k in spec if k not in col]}


def default_period(kind, data_date):
    d = data_date or timezone.localdate()
    if kind == "4w":
        return _saturday_on_or_before(d)
    if kind == "4m":
        return d.replace(day=1)
    return d


def _period_label(kind, period):
    if kind == "4w":
        return f"week of {period:%d-%b-%Y}"
    if kind == "4m":
        return f"{period:%B %Y}"
    return f"data date {period:%d-%b-%Y}"


SCHEDULE_LABEL = {"int": "Internal", "ext": "External"}


def version_label(v, with_schedule=True):
    s = f"{KIND_LABEL[v.kind]} · {_period_label(v.kind, v.period)}" + (f" · revision {v.revision}" if v.revision > 1 else "")
    return f"{s} · {SCHEDULE_LABEL[v.schedule]}" if with_schedule and v.schedule == "ext" else s


def current_versions(project, kind):
    """Latest revision of every period of one kind, newest period first."""
    return list(project.plan_versions.filter(kind=kind, superseded=False).order_by("-period"))


def _fd(d):
    return f"{d:%d-%b-%Y}"


def mandatory_checks(kind, rows, columns, report, data_date=None):
    """Look-ahead checks on each constraint's own columns (“Remarks for …”, “Action date for …”); each one is switched on
    or off in Import & data rules:
      1. (stops the import) every constraint ticked on a Controlled / Uncontrolled activity has its own remarks and action date;
      2. (stops the import) 4-month look-ahead: a data date is entered, and every constraint action date is on or after it;
      3. (warning) a ticked constraint without its own remarks or action date — when check 1 is off."""
    if kind == "ms":
        return
    st = SystemSetting.get()
    issues, bad_rows, blocking = report["issues"], set(), report["blocking"]

    def add(r, field, label, msg, level="error"):
        if level == "error":
            bad_rows.add(r.get("_row"))
        if len(issues) < dr.MAX_ISSUES:
            issues.append({"row": r.get("_row"), "key": r.get("activity_id", ""), "field": field, "label": label, "level": level, "message": msg})
        else:
            report["truncated"] = True

    def missing(r, k):
        has_r, has_d = f"r_{k}" in columns, f"d_{k}" in columns
        return [x for x, ok in (("remarks", has_r and (r.get(f"r_{k}") or "").strip()),
                                ("action date", has_d and (r.get(f"d_{k}") or f"d_{k}" in (r.get("_bad") or [])))) if not ok]

    ticked = [(r, k) for r in rows if r.get("status") in ("Controlled", "Uncontrolled") for k in CKEYS if r.get(f"c_{k}")]
    if st.la_require_remarks_action_date:
        no_rem = no_ad = 0
        for r, k in ticked:
            m = missing(r, k)
            if m:
                no_rem += "remarks" in m
                no_ad += "action date" in m
                add(r, f"r_{k}" if "remarks" in m else f"d_{k}", CLABEL[k], f"{r['status']} activity: “{CLABEL[k]}” is ticked without its own {' and '.join(m)}.")
        if no_rem or no_ad:
            parts = [f"{no_rem} without remarks" if no_rem else "", f"{no_ad} without an action date" if no_ad else ""]
            blocking.append(f"Every constraint ticked on a Controlled or Uncontrolled activity needs its own remarks and action date: {' and '.join(x for x in parts if x)}.")
        report["mandatory_remarks_action_date"] = True
    elif "constraint_remarks_date" in dr.enabled("la"):
        for r in rows:
            for k in CKEYS:
                if r.get(f"c_{k}") and (f"r_{k}" in columns or f"d_{k}" in columns):
                    m = missing(r, k)
                    if m:
                        add(r, f"r_{k}" if "remarks" in m else f"d_{k}", CLABEL[k], f"“{CLABEL[k]}” is ticked without its own {' and '.join(m)}.", "warning")

    if kind == "4m" and st.la_4m_data_date_check:
        report["mandatory_data_date"] = True
        if not data_date:
            blocking.append("Enter the data date of this 4-month look-ahead.")
        else:
            early = 0
            for r in rows:
                for k in CKEYS:
                    d = r.get(f"d_{k}")
                    if r.get(f"c_{k}") and d and d < data_date:
                        early += 1
                        add(r, f"d_{k}", CLABEL[k], f"Action date for {CLABEL[k]} {_fd(d)} is before the data date {_fd(data_date)}.")
            if early:
                blocking.append(f"{early} constraint action date{'s are' if early > 1 else ' is'} before the data date {_fd(data_date)} — every action date must be on or after the data date.")

    if bad_rows:
        idx = {r.get("_row"): i for i, r in enumerate(rows)}
        err = report.get("_error_idx", set()) | {idx[x] for x in bad_rows if x in idx}
        report["_error_idx"] = err
        report["error_rows"] = len(err)
        report["warning_rows"] = max(0, report["warning_rows"] - len(bad_rows))
    if blocking:
        report["will_import"] = 0


def import_plan(project, user, role, wb, file_name, kind, period=None, baseline=False, note="", preview=False, schedule="int", data_date=None, enforce=True, sheet=None):
    """Import a master schedule (kind “ms”) or a weekly / monthly look-ahead (“4w” / “4m”) as a new version of the
    Internal (Al-Ayuni) or External (client) schedule. The two schedules are kept apart: own activities, versions and baseline."""
    if kind not in KIND_LABEL:
        raise ValidationError("Choose the master schedule, the 4-week or the 4-month look-ahead.")
    if schedule not in SCHEDULE_LABEL:
        raise ValidationError("Choose the Internal or the External schedule.")
    pv = project.plan_versions.filter(schedule=schedule)
    pa = project.activities.filter(schedule=schedule)
    p = parse_plan(wb, kind, sheet)
    if not sheet and len(p.get("candidates") or []) > 1 and pa.exists():
        # several look-ahead sheets: start with the one whose activities this project already has
        known = set(pa.values_list("activity_id", flat=True))
        hits = {c["sheet"]: len(known & {r["activity_id"] for r in parse_plan(wb, kind, c["sheet"])["rows"]}) for c in p["candidates"]}
        best = max(hits, key=hits.get)
        if best != p["sheet"] and hits[best] > hits.get(p["sheet"], 0):   # otherwise keep the best-matching headers
            p = parse_plan(wb, kind, best)
    rows = p["rows"]
    rk = "ms" if kind == "ms" else "la"
    cfg = dr.rules(rk)
    existing = {a.activity_id: a for a in pa}
    report = dr.analyse(rk, rows, cfg, columns=p["columns"],
                        existing=[{"activity_id": a.activity_id, "name": a.name, "start": a.start, "finish": a.finish} for a in existing.values()])
    entered = to_date(data_date) if data_date else None
    if data_date and not entered:
        raise ValidationError({"data_date": "Enter a real data date (YYYY-MM-DD)."})
    if entered and kind == "4m":
        p["data_date"] = entered          # the data date entered on the import screen replaces the one read from the file
    if enforce:   # the initial load from the project's own files (seed_demo) takes them as they are
        mandatory_checks(kind, rows, p["columns"], report, entered if kind == "4m" else None)
    period = to_date(period) if period else None
    period = period or default_period(kind, p["data_date"])
    if kind == "4w":
        period = _saturday_on_or_before(period)
    elif kind == "4m":
        period = period.replace(day=1)
    prev = pv.filter(kind=kind, period=period).order_by("-revision").first()
    has_baseline = pv.filter(kind="ms", is_baseline=True).exists()
    ids = {r["activity_id"] for r in rows}
    readiness = defaultdict(lambda: [0, ZERO])
    for r in rows:
        if kind != "ms":
            readiness[r.get("status") or "Not set"][0] += 1
            readiness[r.get("status") or "Not set"][1] += r.get("budget") or ZERO
    info = {
        "kind": kind, "kind_label": KIND_LABEL[kind], "schedule": schedule, "schedule_label": SCHEDULE_LABEL[schedule], "sheet": p["sheet"], "sheets": p.get("candidates", []), "rows": len(rows), "mapped": p["mapped"], "missing": p["missing"],
        "ignored_sheets": p["ignored_sheets"], "ignored_columns": p["ignored_columns"], "unrecognised_columns": p.get("unrecognised_columns", []),
        "data_date": p["data_date"].isoformat() if p["data_date"] else None, "data_date_entered": bool(entered and kind == "4m"), "period": period.isoformat(), "period_label": _period_label(kind, period),
        "revision": (prev.revision + 1) if prev else 1, "replaces": version_label(prev) if prev else None,
        "budget": float(sum((r.get("budget") or ZERO for r in rows), ZERO)),
        "new": len(ids - set(existing)), "matching": len(ids & set(existing)),
        "not_in_master": sorted(ids - {k for k, a in existing.items() if a.in_master})[:50] if kind != "ms" else [],
        "critical": sum(1 for r in rows if r.get("critical_value") is not None and r["critical_value"] <= SystemSetting.get().critical_limit),
        "by_status": {k: {"count": n, "value": float(v)} for k, (n, v) in readiness.items()},
        "by_activity_status": dict(Counter(r.get("activity_status") or "Not set" for r in rows)),
        "flags": {CLABEL[k]: sum(1 for r in rows if r.get(f"c_{k}")) for k in CKEYS} if kind != "ms" else {},
        "data_issues": sum(1 for r in rows if r.get("status") == "No Issue" and any(r.get(f"c_{k}") for k in CKEYS)) if kind != "ms" else 0,
        "baseline": kind == "ms" and (baseline or not has_baseline),
        "quality": dr.public(report),
    }
    if kind == "ms":
        info["will_be_missing"] = sum(1 for k, a in existing.items() if a.in_master and k not in ids)
    if preview:
        return info
    if report["blocking"]:
        raise dr.blocking_error(report)
    rows = dr.apply(rk, rows, cfg, report)
    with transaction.atomic():
        if prev:
            pv.filter(kind=kind, period=period).update(superseded=True)
        v = PlanVersion.objects.create(project=project, schedule=schedule, kind=kind, period=period, revision=info["revision"], data_date=p["data_date"],
                                       file_name=file_name, note=(note or "")[:500], imported_by=user,
                                       stats={k: info[k] for k in ("rows", "budget", "critical", "by_status", "by_activity_status", "flags", "new", "data_date")})
        acts = _apply_master(project, v, rows, existing, info["baseline"], schedule) if kind == "ms" else _ensure_activities(project, rows, existing, schedule)
        PlanLine.objects.bulk_create([PlanLine(version=v, act=acts.get(r["activity_id"]), row=r["_row"], activity_id=r["activity_id"], name=r["name"][:300],
                                               budget=r.get("budget") or ZERO, start=r.get("start"), finish=r.get("finish"),
                                               start_actual=r["start_actual"], finish_actual=r["finish_actual"], critical_value=r.get("critical_value"),
                                               wbs_major=(r.get("wbs_major") or "")[:120], wbs_sub=(r.get("wbs_sub") or "")[:120],
                                               activity_status=r.get("activity_status", ""), status=r.get("status", ""),
                                               flags=[k for k in CKEYS if r.get(f"c_{k}")],
                                               columns=_line_columns(r, p["columns"]))
                                      for r in rows], batch_size=1000)
        if kind == "ms" and schedule == "int":
            project.lookahead_file = file_name
        refresh_windows(project)
        applied = apply_readiness(project, schedule) if kind != "ms" else 0
        if kind == "ms" and SystemSetting.get().lock_master_after_import:
            project.import_locked, project.locked_by, project.locked_at = True, user, timezone.now()
        project.save()
        batch = ImportBatch.objects.create(project=project, kind=rk if kind == "ms" else kind, file_name=file_name, mode="version", rows=len(rows),
                                           added=info["new"], updated=info["matching"], missing=info.get("will_be_missing", 0), details=info, imported_by=user)
        audit(project, user, role, "project", project.pk, f"{version_label(v)} ({SCHEDULE_LABEL[schedule]}) imported", note=f"{file_name}: {len(rows)} activities")
        from apps.controls.services import sync_register
        info["constraints"] = sync_register(project, user, role)
        # 6.19: what the import changed in the constraints (Guided journeys, import history)
        batch.details = {**batch.details, "constraints": {k: int(v) for k, v in (info["constraints"] or {}).items() if isinstance(v, (int, float))}}
        batch.save(update_fields=["details"])
    info["applied"] = applied
    info["version"] = version_dict(v)
    who = (team_with(project, "draft_readiness") if can(role, "approve_readiness") else team_with(project, "approve_readiness")).exclude(pk=getattr(user, "pk", None))
    notify(who, f"{project.code}: {version_label(v)} ({SCHEDULE_LABEL[schedule]}) imported by {user.full_name}", f"{file_name} — {len(rows)} activities.",
           "info", project, f"/p/{project.code}/schedule/versions?kind={kind}")
    return info


def _line_columns(r, cols):
    """Remarks and action date of each constraint, when the file has those columns (6.0 layout)."""
    out = {}
    for k in CKEYS:
        if f"r_{k}" in cols or f"d_{k}" in cols:
            rem, d = (r.get(f"r_{k}") or "").strip(), r.get(f"d_{k}")
            if rem or d or r.get(f"c_{k}"):
                out[k] = {"remarks": rem, "date": d.isoformat() if d else None}
    return out


def _apply_master(project, v, rows, existing, baseline, schedule="int"):
    """The master schedule is the source of the schedule data: name, budget, dates, activity status and the Critical column."""
    limit = SystemSetting.get().critical_limit
    seen, upd, new = set(), [], []
    F = ["name", "budget", "start", "finish", "start_actual", "finish_actual", "activity_status", "critical_value", "critical", "in_master", "missing", "is_new",
         "wbs_major", "wbs_sub"]
    for r in rows:
        seen.add(r["activity_id"])
        a = existing.get(r["activity_id"]) or Activity(project=project, schedule=schedule, activity_id=r["activity_id"], is_new=bool(existing))
        a.name, a.budget, a.start, a.finish = r["name"][:300], r.get("budget") or ZERO, r.get("start"), r.get("finish")
        a.start_actual, a.finish_actual, a.activity_status, a.critical_value = r["start_actual"], r["finish_actual"], r.get("activity_status", ""), r.get("critical_value")
        a.critical = a.critical_value is not None and a.critical_value <= limit
        a.wbs_major, a.wbs_sub = (r.get("wbs_major") or "")[:120], (r.get("wbs_sub") or "")[:120]
        a.in_master, a.missing = True, False
        if baseline:
            a.bl_budget, a.bl_start, a.bl_finish, a.bl_critical_value = a.budget, a.start, a.finish, a.critical_value
        (upd if a.pk else new).append(a)
    for k, a in existing.items():
        if k not in seen and a.in_master:
            a.in_master, a.missing = False, True
            upd.append(a)
    Activity.objects.bulk_create(new, batch_size=1000)
    Activity.objects.bulk_update(upd, F + (["bl_budget", "bl_start", "bl_finish", "bl_critical_value"] if baseline else []), batch_size=1000)
    if baseline:
        project.plan_versions.filter(kind="ms", schedule=schedule).exclude(pk=v.pk).update(is_baseline=False)
        v.is_baseline = True
        v.save(update_fields=["is_baseline"])
    return {a.activity_id: a for a in project.activities.filter(schedule=schedule)}


def _ensure_activities(project, rows, existing, schedule="int"):
    """Activities in a look-ahead sheet that the master schedule does not list are added (marked “not in master”)."""
    new = []
    for r in rows:
        if r["activity_id"] not in existing:
            new.append(Activity(project=project, schedule=schedule, activity_id=r["activity_id"], name=r["name"][:300], budget=r.get("budget") or ZERO,
                                start=r.get("start"), finish=r.get("finish"), activity_status=r.get("activity_status", ""),
                                critical_value=r.get("critical_value"), in_master=False, is_new=True,
                                wbs_major=(r.get("wbs_major") or "")[:120], wbs_sub=(r.get("wbs_sub") or "")[:120]))
            existing[r["activity_id"]] = new[-1]
    Activity.objects.bulk_create(new, batch_size=1000)
    # an activity the master schedule does not list takes its “Critical” (total float) from the look-ahead it comes in
    limit = SystemSetting.get().critical_limit
    acts = {a.activity_id: a for a in project.activities.filter(schedule=schedule)}
    upd = []
    for r in rows:
        a = acts.get(r["activity_id"])
        if a is None or a.in_master or "critical_value" not in r:
            continue
        cv = r.get("critical_value")
        crit = cv is not None and cv <= limit
        if (a.critical_value, a.critical) != (cv, crit):
            a.critical_value, a.critical = cv, crit
            upd.append(a)
    Activity.objects.bulk_update(upd, ["critical_value", "critical"], batch_size=1000)
    return acts


def refresh_windows(project):
    """Window membership (in_4w / in_4m) = listed in the newest 4-week / 4-month version; v4w / v4m = its budgeted total cost there."""
    first = {}
    for sch, kind, f in [(x, k, f) for x in SCHEDULE_LABEL for k, f in (("4w", "v4w"), ("4m", "v4m"))]:
        v = project.plan_versions.filter(schedule=sch, kind=kind, superseded=False).order_by("-period").first()
        vals = {l.activity_id: l.budget for l in v.lines.all()} if v else {}
        flag = "in_" + kind
        upd = []
        for a in project.activities.filter(schedule=sch):
            nv, on = vals.get(a.activity_id, ZERO), a.activity_id in vals
            if getattr(a, f) != nv or getattr(a, flag) != on:
                setattr(a, f, nv)
                setattr(a, flag, on)
                upd.append(a)
        Activity.objects.bulk_update(upd, [f, flag], batch_size=1000)
        first.setdefault(kind, v)   # internal first; the external schedule when there is no internal one
        if not first[kind]:
            first[kind] = v
    if first.get("4w"):
        project.first_week = first["4w"].period
    return first


def apply_readiness(project, schedule=None):
    """Each activity takes its readiness (status, ticked constraints, action date, remarks) from the governing
    look-ahead version that lists it: the latest data date; on the same date the 4-week plan; then the latest import.
    Each constraint's remarks and action date come from the file when it has them (6.0 layout); otherwise they are
    entered in the application and kept while the column stays ticked."""
    if schedule is None:
        return sum(apply_readiness(project, x) for x in SCHEDULE_LABEL)
    allv = {v.pk: v for v in project.plan_versions.filter(schedule=schedule, kind__in=("4w", "4m"))}
    versions = sorted((v for v in allv.values() if not v.superseded), key=lambda v: v.precedence)
    gov = {}
    for v in versions:
        for l in v.lines.all():
            gov[l.activity_id] = (v, l)
    upd, n = [], 0
    for a in project.activities.filter(schedule=schedule):
        if a.activity_id not in gov:
            continue
        v, l = gov[a.activity_id]
        if a.readiness_version_id == v.pk:
            continue
        cur = allv.get(a.readiness_version_id)
        if cur and not cur.superseded and cur.pk != v.pk and cur.precedence > v.precedence:
            continue
        if a.status != l.status and a.ni_state:     # a new readiness from the file: the No Issue classification no longer applies
            clear_ni(a)
        a.status, a.readiness_version = l.status, v
        for k in CKEYS:
            on = k in l.flags
            setattr(a, f"c_{k}", on)
            col = (l.columns or {}).get(k)
            if col is not None:              # the file states this column's remarks and date
                setattr(a, f"r_{k}", col.get("remarks") or "")
                setattr(a, f"d_{k}", dt.date.fromisoformat(col["date"]) if col.get("date") else (getattr(a, f"d_{k}") if on and "date" not in col else None))
            if not on:
                setattr(a, f"d_{k}", None)
                if col is None or not col.get("remarks"):
                    setattr(a, f"r_{k}", "")
        a.action_date, a.remarks = None, ""      # the general Remarks / Action Date are not used (6.6)
        if a.pending:   # drafts on readiness fields the file has just changed are dropped
            a.pending = {k: x for k, x in a.pending.items() if k.startswith(("d_", "r_")) or k in ("action_by",)}
            a.approval = Activity.Approval.DRAFT if a.pending else Activity.Approval.APPROVED
        upd.append(a)
        n += 1
    # one plain UPDATE per activity: a bulk_update of ~40 columns builds one CASE expression per column and peaked at
    # ~400 MB for 5,000 activities (too much for a 512 MB instance); row updates stay flat and are as fast
    fields = ["status", "readiness_version_id", "action_date", "remarks", "pending", "approval", *NI_FIELDS,
              *[f"c_{k}" for k in CKEYS], *[f"d_{k}" for k in CKEYS], *[f"r_{k}" for k in CKEYS]]
    with transaction.atomic():
        for a in upd:
            Activity.objects.filter(pk=a.pk).update(**{f: getattr(a, f) for f in fields})
    return n


def set_baseline(project, version, user, role):
    if not can(role, "lock_imports"):
        raise PermissionDenied("Only the Project Director sets the baseline.")
    if version.kind != "ms":
        raise ValidationError("Only a master schedule version can be the baseline.")
    lines = {l.activity_id: l for l in version.lines.all()}
    upd = []
    with transaction.atomic():
        for a in project.activities.filter(schedule=version.schedule):
            l = lines.get(a.activity_id)
            a.bl_budget, a.bl_start, a.bl_finish, a.bl_critical_value = (l.budget, l.start, l.finish, l.critical_value) if l else (None, None, None, None)
            upd.append(a)
        Activity.objects.bulk_update(upd, ["bl_budget", "bl_start", "bl_finish", "bl_critical_value"], batch_size=1000)
        project.plan_versions.filter(kind="ms", schedule=version.schedule).update(is_baseline=False)
        version.is_baseline = True
        version.save(update_fields=["is_baseline"])
        audit(project, user, role, "project", project.pk, f"Baseline set to {version_label(version)}")
    return version


def version_dict(v):
    return {"id": v.pk, "kind": v.kind, "kind_label": KIND_LABEL[v.kind], "schedule": v.schedule, "schedule_label": SCHEDULE_LABEL[v.schedule],
            "period": v.period.isoformat(), "period_label": _period_label(v.kind, v.period),
            "revision": v.revision, "label": version_label(v), "data_date": v.data_date.isoformat() if v.data_date else None, "file_name": v.file_name,
            "note": v.note, "is_baseline": v.is_baseline, "superseded": v.superseded, "stats": v.stats,
            "imported_by": v.imported_by.full_name if v.imported_by else None, "imported_at": v.imported_at.isoformat()}


def _ldict(l):
    return {"budget": l.budget, "start": l.start, "finish": l.finish, "critical_value": l.critical_value, "activity_status": l.activity_status,
            "status": l.status, "flags": list(l.flags), "name": l.name,
            **{f"d_{k}": _cdate(l, k) for k in CKEYS}, **{f"r_{k}": _crem(l, k) for k in CKEYS}}


def _cdate(l, k):
    """The action date of one constraint of a plan line (its own “Action date for …” column)."""
    x = (l.columns or {}).get(k) or {}
    return dt.date.fromisoformat(x["date"]) if x.get("date") else None


def _crem(l, k):
    return ((l.columns or {}).get(k) or {}).get("remarks") or ""


CMP_FIELDS = [("status", "Readiness"), ("flags", "Constraints"), ("start", "Start"), ("finish", "Finish"), ("budget", "Budgeted total cost"),
              ("critical_value", "Critical"), ("activity_status", "Activity status"),
              *[(f"d_{k}", f"Action date for {CLABEL[k]}") for k in CKEYS], *[(f"r_{k}", f"Remarks for {CLABEL[k]}") for k in CKEYS]]


def compare(a, b):
    """Differences between two versions (a = older / reference, b = newer)."""
    A = {l.activity_id: l for l in a.lines.all()}
    B = {l.activity_id: l for l in b.lines.all()}
    limit = SystemSetting.get().critical_limit
    rows, counts = [], Counter()

    def flags_txt(x):
        return ", ".join(CLABEL[k] for k in x) or "—"

    for k in sorted(set(A) | set(B)):
        la, lb = A.get(k), B.get(k)
        if not la or not lb:
            l = la or lb
            counts["removed" if not lb else "added"] += 1
            rows.append({"activity_id": k, "name": l.name, "change": "removed" if not lb else "added", "diffs": [],
                         "a": {"status": la.status if la else None, "budget": float(la.budget) if la else None},
                         "b": {"status": lb.status if lb else None, "budget": float(lb.budget) if lb else None}})
            continue
        da, db = _ldict(la), _ldict(lb)
        diffs = []
        for f, label in CMP_FIELDS:
            x, y = da[f], db[f]
            if f == "flags":
                x, y = sorted(x), sorted(y)
            if x != y:
                diffs.append({"field": f, "label": label, "from": flags_txt(x) if f == "flags" else _disp(x), "to": flags_txt(y) if f == "flags" else _disp(y)})
                counts[f] += 1
        if da["critical_value"] is not None and db["critical_value"] is not None and (da["critical_value"] <= limit) != (db["critical_value"] <= limit):
            counts["became_critical" if db["critical_value"] <= limit else "left_critical"] += 1
        if diffs:
            counts["changed"] += 1
            rows.append({"activity_id": k, "name": lb.name, "change": "changed", "diffs": diffs,
                         "a": {"status": la.status, "budget": float(la.budget)}, "b": {"status": lb.status, "budget": float(lb.budget)}})
    move = Counter()
    for k in set(A) & set(B):
        if A[k].status != B[k].status:
            move[(A[k].status or "Not set", B[k].status or "Not set")] += 1

    def side(v, L):
        st = defaultdict(lambda: [0, ZERO])
        for l in L.values():
            st[l.status or "Not set"][0] += 1
            st[l.status or "Not set"][1] += l.budget
        return {**version_dict(v), "activities": len(L), "budget": float(sum((l.budget for l in L.values()), ZERO)),
                "critical": sum(1 for l in L.values() if l.critical_value is not None and l.critical_value <= limit),
                "by_status": {s: {"count": n, "value": float(x)} for s, (n, x) in st.items()},
                "flags": {CLABEL[c]: sum(1 for l in L.values() if c in l.flags) for c in CKEYS},
                "cu": sum(1 for l in L.values() if l.status in ("Controlled", "Uncontrolled")),
                # constraints ticked on Controlled / Uncontrolled activities, and how many have their own remarks / action date
                "cu_constraints": sum(len(l.flags) for l in L.values() if l.status in ("Controlled", "Uncontrolled")),
                "cu_remarks": sum(1 for l in L.values() if l.status in ("Controlled", "Uncontrolled") for k in l.flags if _crem(l, k).strip()),
                "cu_action_date": sum(1 for l in L.values() if l.status in ("Controlled", "Uncontrolled") for k in l.flags if _cdate(l, k)),
                "not_started": sum(1 for l in L.values() if l.activity_status == "Not Started"),
                "in_progress": sum(1 for l in L.values() if l.activity_status == "In Progress"),
                "completed": sum(1 for l in L.values() if l.activity_status == "Completed")}
    return {"a": side(a, A), "b": side(b, B), "counts": dict(counts), "common": len(set(A) & set(B)),
            "moves": [{"from": f, "to": t, "n": n} for (f, t), n in move.most_common()], "rows": rows[:3000], "truncated": len(rows) > 3000,
            "pva": plan_vs_actual(a, b, A, B)}


# ---------------------------------------------------------------- actual vs planned
STARTED, DONE = ("In Progress", "Completed"), ("Completed",)


def _vdate(v):
    return v.data_date or v.period


def plan_vs_actual(a, b, A=None, B=None, limit_rows=2000):
    """What the earlier file planned between its data date and the later file's data date, against what the later file
    reports. Nothing is assumed: an activity is *started* when the later file gives it the status In Progress or Completed
    (or an actual start, “A”), *finished* when Completed (or an actual finish); an activity the later file no longer lists
    is counted apart (its progress is not known). Returns None when the later file is not later."""
    if a.kind == "ms" or b.kind == "ms":
        return None
    da, db = _vdate(a), _vdate(b)
    if not da or not db or db <= da:
        return None
    A = A if A is not None else {l.activity_id: l for l in a.lines.all()}
    B = B if B is not None else {l.activity_id: l for l in b.lines.all()}
    limit = SystemSetting.get().critical_limit

    def started(l):
        return l.activity_status in STARTED or l.start_actual

    def finished(l):
        return l.activity_status in DONE or l.finish_actual

    def blank():
        return {"planned": 0, "planned_value": ZERO, "done": 0, "done_value": ZERO, "not_done": 0, "not_done_value": ZERO, "not_listed": 0, "not_listed_value": ZERO}

    res = {"start": blank(), "finish": blank()}
    by_ready = defaultdict(lambda: {"planned": 0, "done": 0, "not_done": 0, "not_listed": 0})
    late, ahead, ahead_value = [], 0, ZERO
    for k, la in A.items():
        lb = B.get(k)
        for what, test_a, date_a, test_b in (("start", started, la.start, started), ("finish", finished, la.finish, finished)):
            if test_a(la) or not date_a or not (da <= date_a < db):
                continue                     # already done in the earlier file, or not planned in the period
            r = res[what]
            r["planned"] += 1
            r["planned_value"] += la.budget
            outcome = "not_listed" if lb is None else "done" if test_b(lb) else "not_done"
            r[outcome] += 1
            r[f"{outcome}_value"] += la.budget
            if what == "start":
                by_ready[la.status or "Not set"]["planned"] += 1
                by_ready[la.status or "Not set"][outcome] += 1
            if outcome == "not_done":
                new = lb.start if what == "start" else lb.finish
                late.append({"activity_id": k, "name": la.name, "what": what, "planned": _d(date_a), "now": _d(new),
                             "slip": (new - date_a).days if new else None, "readiness": la.status, "budget": float(la.budget),
                             "critical": lb.critical_value is not None and lb.critical_value <= limit, "activity_status": lb.activity_status,
                             "remarks": "; ".join(f"{CLABEL[c]}: {_crem(la, c)}" for c in la.flags if _crem(la, c))[:300]})
        if lb is not None and not started(la) and la.start and la.start >= db and started(lb):
            ahead += 1
            ahead_value += la.budget
    for r in res.values():
        r["rate"] = round(100 * r["done"] / (r["planned"] - r["not_listed"]), 1) if r["planned"] - r["not_listed"] else None
        r["value_rate"] = round(float(100 * r["done_value"] / (r["planned_value"] - r["not_listed_value"])), 1) if r["planned_value"] - r["not_listed_value"] else None
        for x in [x for x in r if x.endswith("_value")]:
            r[x] = float(r[x])
    order = {"No Issue": 0, "Controlled": 1, "Uncontrolled": 2}
    ready = [{"readiness": s, **v, "rate": round(100 * v["done"] / (v["planned"] - v["not_listed"]), 1) if v["planned"] - v["not_listed"] else None}
             for s, v in sorted(by_ready.items(), key=lambda x: order.get(x[0], 9))]
    late.sort(key=lambda x: (x["what"] != "start", -(x["slip"] or 0), -x["budget"]))
    return {"from": version_dict(a), "to": version_dict(b), "period_from": _d(da), "period_to": _d(db), "days": (db - da).days,
            "start": res["start"], "finish": res["finish"], "by_readiness": ready, "ahead": ahead, "ahead_value": float(ahead_value),
            "late": late[:limit_rows], "late_total": len(late)}


def latest_plan_vs_actual(project, kind, schedule=None):
    """Actual vs planned between the two latest look-ahead files of one kind (and schedule): the last period's plan
    against what the current file reports. None until two files with different data dates are imported."""
    if is_portfolio(project) or kind not in ("4w", "4m"):
        return None
    for sch in ([schedule] if schedule else shown_schedules(project)):
        vs = list(project.plan_versions.filter(kind=kind, schedule=sch, superseded=False).order_by("-period")[:2])
        if len(vs) == 2:
            r = plan_vs_actual(vs[1], vs[0], limit_rows=200)
            if r:
                r["schedule"] = sch
                return r
    return None


# ---------------------------------------------------------------- summaries
def _saturday_on_or_before(d):
    """Start of the look-ahead week containing d (week start day from System settings; Saturday by default)."""
    return d - dt.timedelta(days=(d.weekday() - SystemSetting.get().week_start_day) % 7)


def _d(v):
    return v.isoformat() if v else None


def data_issue(status, checked):
    """Data validation issue: readiness “No Issue” while constraints are ticked."""
    return status == "No Issue" and bool(checked)


def consistency_errors(eff):
    """Rules between readiness and the constraints, applied when the PCM submits and when the PD updates."""
    st = SystemSetting.get()
    ticked = [k for k in CKEYS if eff.get(f"c_{k}") in (True, "true")]
    errs = {}
    if st.block_no_issue_constraints and eff.get("status") == "No Issue" and ticked:
        errs["status"] = [f"Data validation issue: readiness is No Issue but constraints are selected ({', '.join(CLABEL[k] for k in ticked)}). Clear them or change the readiness."]
    if st.require_action_dates:
        for k in ticked:
            if not eff.get(f"d_{k}"):
                errs[f"d_{k}"] = [f"Enter the action date for “{CLABEL[k]}”."]
    return errs


def risk_for(value, due):
    s = SystemSetting.get()
    levels = ["Low", "Medium", "High", "Critical"]
    i = 3 if value >= s.risk_critical else 2 if value >= s.risk_high else 1 if value >= s.risk_medium else 0
    if due and due < timezone.localdate():
        i = min(3, i + 1)
    return levels[i]


def party_of(checked, action_by=""):
    """Responsible department of an activity: the one entered in the app; otherwise the department its ticked constraints map to
    (Reference data → Constraint departments) when they all map to the same one; “Multiple parties” or “Not assigned” otherwise."""
    from apps.core.departments import column_map, normalize
    if action_by:
        return normalize(action_by)
    m = column_map()
    owners = {m.get(k) or COWNER[k] for k in checked}
    return owners.pop() if len(owners) == 1 else "Multiple parties" if owners else "Not assigned"


def due_of(a, checked, preview=False):
    g = (lambda f: a.effective(f)) if preview else (lambda f: getattr(a, f))
    ds = [to_date(g(f"d_{k}")) for k in checked]
    ds = [d for d in ds if d]
    return min(ds) if ds else None


def window_rows(project, horizon, version=None, preview=False):
    """Rows of a look-ahead window: the current activities (approved readiness, or with drafts in preview) or one stored version."""
    out = []
    if version is not None:
        for l in version.lines.all():
            out.append({"id": l.activity_id, "schedule": version.schedule, "name": l.name, "value": l.budget, "status": l.status, "flags": list(l.flags), "party": party_of(l.flags),
                        "due": l.action_date, "start": l.start, "finish": l.finish, "critical_value": l.critical_value, "activity_status": l.activity_status,
                        "project_id": project.pk if not is_portfolio(project) else None})
        return out
    for a in shown(project, Activity).filter(**{IN[horizon]: True}):
        ch = a.checked(preview)
        st = (a.effective("status") if preview else a.status) or ""
        g = (lambda f: a.effective(f)) if preview else (lambda f: getattr(a, f))
        out.append({"id": a.activity_id, "pk": a.pk, "schedule": a.schedule, "name": a.name, "value": getattr(a, horizon), "status": st, "flags": ch,
                    "dates": {k: to_date(g(f"d_{k}")) for k in ch},
                    "party": party_of(ch, a.effective("action_by") if preview else a.action_by), "due": due_of(a, ch, preview),
                    "start": a.start, "finish": a.finish, "critical_value": a.critical_value, "activity_status": a.activity_status,
                    "project_id": a.project_id, "pending": bool(a.pending), "ni_confirmed": bool(a.ni_confirmed and st == "No Issue")})
    return out


def summarize(project, horizon, preview=False, week1=None, version_id=None):
    if horizon not in HORIZONS:
        raise ValidationError("Unknown horizon")
    cfg = SystemSetting.get()
    kind = {"v4w": "4w", "v4m": "4m"}[horizon]
    n_weeks = {"v4w": cfg.weeks_4w, "v4m": cfg.weeks_4m}[horizon]
    version = None
    if version_id and not is_portfolio(project):
        version = project.plan_versions.filter(sched_q(project), pk=version_id, kind=kind).first()
        if not version:
            raise ValidationError("Unknown version")
    pva = None if version_id else latest_plan_vs_actual(project, kind)
    currents = [] if is_portfolio(project) else [v for v in (project.plan_versions.filter(schedule=x, kind=kind, superseded=False).order_by("-period").first()
                                                             for x in shown_schedules(project)) if v]
    current = currents[0] if currents else None
    rows = window_rows(project, horizon, version, preview)
    limit = cfg.critical_limit
    tot = sum((r["value"] for r in rows), ZERO)
    by_status, counts = defaultdict(lambda: ZERO), defaultdict(int)
    parties, cols = {}, {}
    for r in rows:
        v, s = r["value"], r["status"] or ""
        by_status[s] += v
        counts[s] += 1
        if s in ("Controlled", "Uncontrolled"):
            for k in (r["flags"] or ["_none"]):
                o = cols.setdefault(k, {"Controlled": [0, ZERO], "Uncontrolled": [0, ZERO]})
                o[s][0] += 1
                o[s][1] += v
        if s == "Uncontrolled":
            p = parties.setdefault(r["party"], {"v": ZERO, "c": defaultdict(lambda: ZERO), "dues": [], "starts": [], "n": 0})
            p["v"] += v
            p["n"] += 1
            for k in (r["flags"] or ["_none"]):
                p["c"][CLABEL.get(k, "No constraint selected")] += v
            if r["due"]:
                p["dues"].append(r["due"])
            if r["start"]:
                p["starts"].append(r["start"])
    uv = by_status.get("Uncontrolled", ZERO)
    latest_case = {}
    if version is None:
        for c in project.cases.filter(sched_q(project), horizon=horizon).order_by("created_at"):
            latest_case[c.party] = c
    plist = []
    for name, p in parties.items():
        due = min(p["dues"]) if p["dues"] else None
        es = min(p["starts"]) if p["starts"] else None
        cands = [x for x in [es, due + dt.timedelta(days=1) if due else None] if x]
        c = latest_case.get(name)
        plist.append({"party": name, "value": float(p["v"]), "share": float(p["v"] / uv) if uv else 0, "activities": p["n"],
                      "due": due.isoformat() if due else None, "work_start": max(cands).isoformat() if cands else None,
                      "conclusions": sorted([{"name": k, "value": float(x)} for k, x in p["c"].items()], key=lambda x: -x["value"]),
                      "case": {"id": c.pk, "number": c.number, "step": c.step} if c else None})
    plist.sort(key=lambda p: (p["work_start"] or "9", p["due"] or "9", -p["value"]))
    src = version or current
    if week1 is None:
        week1 = src.period if src and kind == "4w" else _saturday_on_or_before(src.data_date or src.period) if src else _saturday_on_or_before(timezone.localdate())
    weeks = [(week1 + dt.timedelta(days=7 * i)).isoformat() for i in range(n_weeks)]
    win = None
    if src:   # the window the file covers: data date → latest start of its not-started activities
        start = src.data_date or src.period
        ns = [r["start"] for r in rows if r["start"] and r["activity_status"] != "In Progress" and r["start"] >= start]
        end = max(ns) if ns else start
        win = {"from": start.isoformat(), "to": end.isoformat(), "weeks": n_weeks, "days": (end - start).days + 1}
    big = max(plist, key=lambda p: p["value"]) if plist else None
    label = HORIZONS[horizon]
    crit = [r for r in rows if r["critical_value"] is not None and r["critical_value"] <= limit]
    cnt = lambda k: counts.get(k, 0)
    headline = (f"{len(rows):,} activities in the {label} look-ahead: {cnt('No Issue')} ready (No Issue), {cnt('Controlled')} Controlled, {cnt('Uncontrolled')} Uncontrolled"
                + (f" · {sum(1 for r in crit if r['status'] != 'No Issue' and r['activity_status'] != 'Completed')} critical not ready" if crit else "")
                if rows else f"No activities in the {label} look-ahead for this selection.")
    by_project = []
    if is_portfolio(project):
        bp = defaultdict(lambda: {"total": ZERO, "uncontrolled": ZERO, "controlled": ZERO, "ok": ZERO})
        for r in rows:
            o = bp[r["project_id"]]
            o["total"] += r["value"]
            key = {"Uncontrolled": "uncontrolled", "Controlled": "controlled", "No Issue": "ok"}.get(r["status"])
            if key:
                o[key] += r["value"]
        by_project = sorted([{"project_id": pid, "code": project.codes.get(pid, "?"), **{k: float(x) for k, x in o.items()}} for pid, o in bp.items()],
                            key=lambda x: -x["total"])
    periods = defaultdict(lambda: {"total": ZERO, "s": defaultdict(lambda: ZERO), "n": 0})
    for r in rows:
        if not r["start"]:
            continue
        if kind == "4w":
            k = max(_saturday_on_or_before(r["start"]), dt.date.fromisoformat(weeks[0])).isoformat()
        else:
            k = max(r["start"].replace(day=1), (win and dt.date.fromisoformat(win["from"]).replace(day=1)) or r["start"].replace(day=1)).isoformat()
        periods[k]["total"] += r["value"]
        periods[k]["s"][r["status"] or "Not set"] += r["value"]
        periods[k]["n"] += 1
    today = timezone.localdate()
    acts_cols = []
    for k in CKEYS:
        sel = [r for r in rows if k in r["flags"]]
        if not sel:
            continue
        ds = [r.get("dates", {}).get(k) for r in sel]
        open_ = [(r, d) for r, d in zip(sel, ds) if r["activity_status"] != "Completed"]
        acts_cols.append({"key": k, "name": CLABEL[k], "party": COWNER[k], "activities": len(sel),
                          "controlled": sum(1 for r in sel if r["status"] == "Controlled"), "uncontrolled": sum(1 for r in sel if r["status"] == "Uncontrolled"),
                          "no_issue": sum(1 for r in sel if r["status"] == "No Issue"),
                          "with_date": sum(1 for d in ds if d), "without_date": sum(1 for d in ds if not d),
                          "overdue": sum(1 for r, d in open_ if d and d < today), "next_due": min((d for r, d in open_ if d and d >= today), default=None),
                          "value": float(sum((r["value"] for r in sel), ZERO)), "critical": sum(1 for r in sel if r in crit)})
    at_risk = sorted([r for r in crit if r["status"] != "No Issue" and r["activity_status"] != "Completed"], key=lambda r: (r["start"] or dt.date.max, r["critical_value"]))
    issues = [r for r in rows if data_issue(r["status"], r["flags"])]
    versions = [] if is_portfolio(project) else [version_dict(v) for v in project.plan_versions.filter(sched_q(project), kind=kind).order_by("schedule", "-period", "-revision")]
    return {
        "by_project": by_project, "portfolio": is_portfolio(project),
        "horizon": horizon, "label": label, "headline": headline, "preview": preview and version is None, "generated_at": timezone.now().isoformat(),
        "total": float(tot), "activities": len(rows),
        "by_status": {k or "Not set": {"value": float(v), "count": counts.get(k, 0), "share": float(v / tot) if tot else 0} for k, v in by_status.items()},
        "uncontrolled": float(uv), "parties": plist, "weeks": weeks, "week1": week1.isoformat(), "window": win,
        "columns": [{"key": k, "name": CLABEL.get(k, "No constraint selected"), "party": COWNER.get(k, "—"),
                     **{s: {"count": o[s][0], "value": float(o[s][1])} for s in ("Controlled", "Uncontrolled")}}
                    for k, o in sorted(cols.items(), key=lambda kv: CKEYS.index(kv[0]) if kv[0] in CKEYS else 99)],
        "periods": [{"period": k, "total": float(o["total"]), "count": o["n"], "status": {s: float(x) for s, x in o["s"].items()}} for k, o in sorted(periods.items())],
        "critical": {"count": len(crit), "value": float(sum((r["value"] for r in crit), ZERO)),
                     "uncontrolled": sum(1 for r in crit if r["status"] == "Uncontrolled"), "controlled": sum(1 for r in crit if r["status"] == "Controlled")},
        "by_activity_status": dict(Counter(r["activity_status"] or "Not set" for r in rows)),
        "column_actions": [{**c, "next_due": c["next_due"].isoformat() if c["next_due"] else None} for c in acts_cols],
        "no_column": {s_: sum(1 for r in rows if r["status"] == s_ and not r["flags"]) for s_ in ("Controlled", "Uncontrolled")},
        "data_issues": len(issues),
        "no_issue_confirmation": None if version is not None else confirmation_counts(rows),
        "critical_at_risk": [{"activity_id": r["id"], "pk": r.get("pk"), "schedule": r.get("schedule"), "name": r["name"], "start": _d(r["start"]), "finish": _d(r["finish"]), "critical_value": r["critical_value"],
                              "status": r["status"], "activity_status": r["activity_status"], "columns": [CLABEL[k] for k in r["flags"]], "due": _d(r["due"])} for r in at_risk[:40]],
        "critical_at_risk_count": len(at_risk),
        "pending_changes": sum(1 for r in rows if r.get("pending")),
        "version": version_dict(version) if version else None, "current": version_dict(current) if current else None, "versions": versions,
        "currents": [version_dict(v) for v in currents], "plan_vs_actual": pva, "schedules": shown_schedules(project),
        "by_schedule": {x: sum(1 for r in rows if r.get("schedule") == x) for x in ("int", "ext")},
        "lineage": {"file": src.file_name if src else None, "imported_at": src.imported_at.isoformat() if src else None,
                    "imported_by": src.imported_by.full_name if src and src.imported_by else None,
                    "value_field": "Budgeted Total Cost of the activities in the plan", "register_rows": len(rows)},
    }


# ---------------------------------------------------------------- PCM → PD approval
def _check_input(field, value):
    """Friendly 400 for values that cannot be stored (bad date / number, too long)."""
    f = MANUAL_FIELDS.get(field) or IMPORTED_FIELDS.get(field)
    t = f[2]
    if value not in (None, "") and dr.bad_value("money" if t == "money" else t, value):
        raise ValidationError({field: [f"“{str(value)[:30]}” is not a valid {'date' if t == 'date' else 'amount'} for {f[0]}."]})
    if t == "bool":
        return
    if t == "date" and value:
        d = to_date(value)
        if d and not (dr.DATE_MIN <= d <= dr.DATE_MAX):
            raise ValidationError({field: [f"{f[0]} must be between 2000 and 2100."]})
    if t == "money" and value not in (None, "") and (to_dec(value) or 0) < 0:
        raise ValidationError({field: [f"{f[0]} cannot be negative."]})
    if t in ("text", "list") and isinstance(value, str) and len(value) > (2000 if t == "text" else 200):
        raise ValidationError({field: [f"{f[0]} is too long."]})


def _effective(a):
    return {**{k: getattr(a, k) for k in [*IMPORTED_FIELDS, *MANUAL_FIELDS, "activity_id", "name"]},
            **{k: _as_model_value(k, v) for k, v in (a.pending or {}).items() if k in MANUAL_FIELDS}}


def _coerce(field, value):
    t = (MANUAL_FIELDS.get(field) or IMPORTED_FIELDS.get(field))[2]
    if t == "bool":
        return bool(value) and value not in ("false", "0")
    if t == "date":
        d = to_date(value) if value else None
        return d.isoformat() if d else None
    if t == "money":
        return str(to_dec(value) or ZERO)
    return (value or "").strip() if isinstance(value, str) else (value or "")


def _as_model_value(field, value):
    t = (MANUAL_FIELDS.get(field) or IMPORTED_FIELDS.get(field))[2]
    if t == "bool":
        return bool(value)
    if t == "date":
        return to_date(value) if value else None
    if t == "money":
        return to_dec(value) or ZERO
    return value or ""


def _disp(v):
    if isinstance(v, bool):
        return "Yes" if v else ""
    if isinstance(v, (dt.date, dt.datetime)):
        return v.isoformat()
    if isinstance(v, Decimal):
        return str(v)
    return "" if v is None else str(v)


def _department(v):
    """Responsible department of an activity: one of the Responsible department list (earlier names are mapped)."""
    from apps.core.departments import departments, normalize
    v = normalize(str(v or ""))
    if v and v not in departments():
        raise ValidationError({"action_by": "Choose a department from the Responsible department list."})
    return v


def draft(activity, changes, user, role, allow_new_values):
    if not can(role, "draft_readiness"):
        raise PermissionDenied("Your role does not draft readiness changes.")
    pend = dict(activity.pending or {})
    for f, v in changes.items():
        if f not in MANUAL_FIELDS:
            continue
        _check_input(f, v)
        v = _coerce(f, v)
        lk = MANUAL_FIELDS[f][1]
        if f == "action_by":
            v = _department(v)
        elif lk and v:
            if allow_new_values:
                ensure_lookup_values(lk, [v], user, activity.project)
        if _disp(getattr(activity, f)) == _disp(v) or (not getattr(activity, f) and not v):
            pend.pop(f, None)
        else:
            pend[f] = v
    for k in CKEYS:   # an action date belongs to a ticked constraint
        on = pend.get(f"c_{k}", getattr(activity, f"c_{k}"))
        if not on:
            for x in (f"d_{k}", f"r_{k}"):
                if getattr(activity, x):
                    pend[x] = "" if x[0] == "r" else None
                else:
                    pend.pop(x, None)
    activity.pending = pend
    activity.approval = Activity.Approval.DRAFT if pend else Activity.Approval.APPROVED
    activity.save(update_fields=["pending", "approval", "updated_at"])
    return activity


def _changes(a):
    return [{"field": f, "label": MANUAL_FIELDS[f][0], "from": _disp(getattr(a, f)), "to": _disp(v)} for f, v in (a.pending or {}).items()]


def confirmation_counts(rows):
    """No Issue rows of a window: how many are Confirmed (by the PM or automatically after 24 hours)."""
    ni = [r for r in rows if r["status"] == "No Issue"]
    ok = [r for r in ni if r.get("ni_confirmed")]
    return {"total": len(ni), "confirmed": len(ok), "not_confirmed": len(ni) - len(ok),
            "value_confirmed": float(sum((r["value"] for r in ok), ZERO)), "value_not_confirmed": float(sum((r["value"] for r in ni if r not in ok), ZERO)),
            "share": round(len(ok) / len(ni), 4) if ni else None}


def submit(project, acts, user, role):
    if not can(role, "draft_readiness"):
        raise PermissionDenied("Your role does not submit readiness changes.")
    cfg = dr.rules("la")
    req = [k for k in cfg["required"] if k in MANUAL_FIELDS] if cfg["enforce_in_forms"] else []
    if req:
        gaps = []
        for a in acts:
            if a.pending and a.approval != Activity.Approval.SUBMITTED:
                eff = _effective(a)
                miss = [MANUAL_FIELDS[k][0] for k in req if eff.get(k) in (None, "")]
                if miss:
                    gaps.append(f"{a.activity_id} ({', '.join(miss)})")
        if gaps:
            more = f" and {len(gaps) - 5} more" if len(gaps) > 5 else ""
            raise ValidationError(f"Fill in the required fields before submitting: {'; '.join(gaps[:5])}{more}. Required fields are set in System settings → Import & data rules.")
    bad = []
    for a in acts:
        if a.pending and a.approval != Activity.Approval.SUBMITTED:
            e = consistency_errors(_effective(a))
            if e:
                bad.append(f"{a.activity_id}: {next(iter(e.values()))[0]}")
    if bad:
        raise ValidationError(" ".join(bad[:5]) + (f" (and {len(bad) - 5} more)" if len(bad) > 5 else ""))
    n = 0
    for a in acts:
        if a.pending and a.approval != Activity.Approval.SUBMITTED:
            a.approval = Activity.Approval.SUBMITTED
            a.save(update_fields=["approval", "updated_at"])
            audit(project, user, role, "activity", a.pk, "Submitted for approval", _changes(a))
            n += 1
    if n:
        notify(team_with(project, "approve_readiness"), f"{project.code}: {n} readiness change{'s' if n > 1 else ''} to approve",
               f"Submitted by {user.full_name}", "warning", project, "/inbox")
    return n


def approve(project, acts, user, role):
    if not can(role, "approve_readiness"):
        raise PermissionDenied("Your role does not approve readiness changes.")
    n = 0
    for a in acts:
        if a.approval != Activity.Approval.SUBMITTED:
            continue
        ch = _changes(a)
        for f, v in a.pending.items():
            setattr(a, f, _as_model_value(f, v))
        a.pending, a.approval, a.return_note = {}, Activity.Approval.APPROVED, ""
        a.save()
        audit(project, user, role, "activity", a.pk, "Approved by PD", ch)
        n += 1
    if n:
        from apps.controls.services import sync_register
        sync_register(project, user, role)
        notify(team_with(project, "draft_readiness"), f"{project.code}: {n} change{'s' if n > 1 else ''} approved", f"Approved by {user.full_name}", "success", project,
               f"/p/{project.code}/lookahead/4m?approval=approved")
    return n


def return_to_pcm(project, acts, user, role, note):
    if not can(role, "approve_readiness"):
        raise PermissionDenied("Your role does not return readiness changes.")
    if not (note or "").strip():
        raise ValidationError("A reason is required.")
    n = 0
    for a in acts:
        if a.approval == Activity.Approval.SUBMITTED:
            a.approval, a.return_note = Activity.Approval.RETURNED, note
            a.save(update_fields=["approval", "return_note", "updated_at"])
            audit(project, user, role, "activity", a.pk, "Returned to PCM", _changes(a), note)
            n += 1
    if n:
        notify(team_with(project, "draft_readiness"), f"{project.code}: {n} change{'s' if n > 1 else ''} returned by PD", note, "danger", project, "/inbox")
    return n


def discard(project, a, user, role):
    if not can(role, "draft_readiness"):
        raise PermissionDenied("Your role does not discard drafts.")
    audit(project, user, role, "activity", a.pk, "Draft discarded", _changes(a))
    a.pending, a.approval = {}, Activity.Approval.APPROVED
    a.save(update_fields=["pending", "approval", "updated_at"])


def pd_update(project, a, changes, note, user, role):
    if not can(role, "update_readiness"):
        raise PermissionDenied("Your role does not update values directly.")
    if not (note or "").strip():
        raise ValidationError("A reason is required for a PD update.")
    ch = []
    for f, v in changes.items():
        if f in MANUAL_FIELDS or f in IMPORTED_FIELDS:
            _check_input(f, v)
    after = {**_effective(a), **{f: _as_model_value(f, _coerce(f, v)) for f, v in changes.items() if f in MANUAL_FIELDS or f in IMPORTED_FIELDS}}
    errs, _ = dr.form_errors("la", after, required_only=[k for k in dr.LOCKED["la"]])
    errs = {**errs, **consistency_errors({**after, **{f"d_{k}": (after.get(f"d_{k}") if after.get(f"c_{k}") else None) for k in CKEYS}})}
    if errs:
        raise ValidationError(errs)
    for f, v in changes.items():
        if f not in MANUAL_FIELDS and f not in IMPORTED_FIELDS:
            continue
        new = _as_model_value(f, _coerce(f, v))
        if f == "action_by":
            new = _department(new)
        if _disp(getattr(a, f)) != _disp(new):
            ch.append({"field": f, "label": (MANUAL_FIELDS.get(f) or IMPORTED_FIELDS[f])[0], "from": _disp(getattr(a, f)), "to": _disp(new)})
            setattr(a, f, new)
            if a.pending:
                a.pending.pop(f, None)
            lk = (MANUAL_FIELDS.get(f) or (None, None))[1]
            if lk and new and f != "action_by":
                ensure_lookup_values(lk, [new], user, project)
    for k in CKEYS:
        if not getattr(a, f"c_{k}") and getattr(a, f"d_{k}"):
            ch.append({"field": f"d_{k}", "label": MANUAL_FIELDS[f"d_{k}"][0], "from": _disp(getattr(a, f"d_{k}")), "to": ""})
            setattr(a, f"d_{k}", None)
        if not getattr(a, f"c_{k}") and getattr(a, f"r_{k}"):
            ch.append({"field": f"r_{k}", "label": MANUAL_FIELDS[f"r_{k}"][0], "from": getattr(a, f"r_{k}"), "to": ""})
            setattr(a, f"r_{k}", "")
    if not ch:
        return 0
    if not a.pending and a.approval in (Activity.Approval.DRAFT, Activity.Approval.SUBMITTED):
        a.approval = Activity.Approval.APPROVED
    a.save()
    audit(project, user, role, "activity", a.pk, "Updated by PD", ch, note)
    if any(c["field"] in ("status", "action_by", "start", "budget") or c["field"][:2] in ("c_", "d_", "r_") for c in ch):
        from apps.controls.services import sync_register
        sync_register(project, user, role)
    return len(ch)


# ---------------------------------------------------------------- acceptance cases
def not_escalated(project, horizon):
    in_case = set(AcceptanceCase.activities.through.objects.filter(**scope(project, "acceptancecase__project")).values_list("activity_id", flat=True))
    return [a for a in shown(project, Activity).filter(status="Uncontrolled", **{IN[horizon]: True}) if a.pk not in in_case]


def create_cases(project, horizon, user, role):
    if not can(role, "submit_cases"):
        raise PermissionDenied("Your role does not submit uncontrolled works for acceptance.")
    groups = defaultdict(list)
    for a in not_escalated(project, horizon):     # one case per schedule and responsible party
        groups[(a.schedule, party_of(a.checked(), a.action_by))].append(a)
    made = []
    n = project.cases.count()
    with transaction.atomic():
        for (sch, party), acts in groups.items():
            n += 1
            value = sum((getattr(a, horizon) for a in acts), ZERO)
            dues = [d for d in (due_of(a, a.checked()) for a in acts) if d]
            due = min(dues) if dues else None
            c = AcceptanceCase.objects.create(project=project, schedule=sch, number=f"UWA-{project.code}-{n:03d}", party=party, horizon=horizon, value=value,
                                              earliest_due=due, risk=risk_for(value, due), created_by=user)
            c.activities.set(acts)
            CaseEvent.objects.create(case=c, user=user, role=role, step="pd", action="submitted",
                                     note=f"{len(acts)} uncontrolled activities · {money_m(value)} ({HORIZONS[horizon]} value)")
            made.append(c)
    if made:
        notify(global_with("decide_case_vp"), f"{project.code}: {len(made)} uncontrolled-works case{'s' if len(made) > 1 else ''} to review",
               f"{money_m(sum((c.value for c in made), ZERO))} submitted by {user.full_name}", "warning", project, "/inbox")
    return made


def decide(case, user, role, action, note="", target=None, risk=None, saving=None):
    project = case.project
    now = timezone.now()
    if action not in ("accept", "reduce", "respond"):
        raise ValidationError("Choose a decision.")
    if risk and risk not in ("Low", "Medium", "High", "Critical"):
        raise ValidationError({"risk": ["Choose Low, Medium, High or Critical."]})
    note = str(note or "").strip()[:2000]
    for k, v, label in (("target", target, "Target cost reduction"), ("saving", saving, "Cost reduction achieved")):
        if v in (None, ""):
            continue
        n = to_dec(v)
        if n is None:
            raise ValidationError({k: [f"{label} must be an amount."]})
        if n < 0:
            raise ValidationError({k: [f"{label} cannot be negative."]})
        if n > case.value:
            raise ValidationError({k: [f"{label} cannot exceed the case value ({money_m(case.value)})."]})
    if action in ("accept", "reduce"):
        if not can(role, STEP_PERM.get(case.step, "-")):
            raise PermissionDenied("This case is not waiting for your decision.")
        if risk:
            case.risk = risk
        if action == "accept":
            nxt = {"vp": "ceo", "ceo": "board", "board": "done"}[case.step]
            CaseEvent.objects.create(case=case, user=user, role=role, step=case.step, action="confirmed" if case.step == "board" else "accepted",
                                     note=note or "", risk=risk or "")
            case.step, case.step_since = nxt, now
            if nxt == "done":
                case.closed_at = now
                notify(team_with(project, "submit_cases", "draft_readiness"), f"{project.code}: {case.number} accepted by the Board", f"{case.party} — {money_m(case.value_to_accept)}",
                       "success", project, f"/p/{project.code}/lookahead/acceptance/{case.pk}")
            else:
                notify(global_with(STEP_PERM[nxt]), f"{project.code}: {case.number} awaits your decision",
                       f"{case.party} — {money_m(case.value_to_accept)}, risk {case.risk}", "warning", project, f"/p/{project.code}/lookahead/acceptance/{case.pk}")
        else:
            if not (note or "").strip():
                raise ValidationError("A comment is required when asking for cost reduction.")
            CaseEvent.objects.create(case=case, user=user, role=role, step=case.step, action="cost_reduction", note=note, target=to_dec(target) if target else None, risk=risk or "")
            case.cr_from, case.step, case.step_since = case.step, "cr", now
            notify(team_with(project, "submit_cases"), f"{project.code}: cost reduction required on {case.number}", f"{ROLE_LABELS[role]}: {note}", "danger", project,
                   f"/p/{project.code}/lookahead/acceptance/{case.pk}")
    elif action == "respond":
        if not can(role, "submit_cases") or case.step != "cr":
            raise PermissionDenied("Only the Project Director answers a cost-reduction request.")
        if not (note or "").strip():
            raise ValidationError("Describe the cost-reduction measures.")
        CaseEvent.objects.create(case=case, user=user, role=role, step="cr", action="plan", note=note, saving=to_dec(saving) or ZERO)
        case.step, case.cr_from, case.step_since = case.cr_from, "", now
        notify(global_with(STEP_PERM[case.step]), f"{project.code}: cost-reduction plan on {case.number}", f"Saving {money_m(to_dec(saving) or 0)}",
               "warning", project, f"/p/{project.code}/lookahead/acceptance/{case.pk}")
    else:
        raise ValidationError("Unknown action")
    case.save()
    audit(project, user, role, "case", case.pk, f"Case {action}", note=note or "")
    return case


def case_label(c):
    if c.step == "done":
        s = c.savings
        return f"Accepted by the Board with cost reduction −{money_m(s)}" if s else "Accepted by the Board as is"
    if c.step == "cr":
        return f"Cost reduction requested by {ROLE_LABELS[STEP_ROLE[c.cr_from]]} — awaiting PD"
    return "Awaiting " + ROLE_LABELS[STEP_ROLE[c.step]]
