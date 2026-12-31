"""Data rules for imports and forms: required fields, duplicate handling and record validation.

One engine serves the master schedule ("ms") and the 4-week / 4-month look-ahead sheets ("la").
Administrators configure the rules in System settings → Import & data rules (stored in SystemSetting.import_rules).

Each check returns plain-language messages that are shown to users as they are.
"""
import datetime as dt
from collections import defaultdict
from decimal import Decimal

from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .excel import norm, to_date, to_dec

KINDS = {"ms": "Master schedule", "la": "4-week / 4-month look-ahead"}
KEY = {"ms": "activity_id", "la": "activity_id"}
# key fields (and the activity name) are always required — the record cannot exist without them
LOCKED = {"ms": {"activity_id", "name"}, "la": {"activity_id", "name"}}

DUPLICATE_OPTIONS = {
    "block": "Not allowed — stop the import and list the duplicates",
    "first": "Allowed — keep the first row of each duplicate, skip the others",
    "last": "Allowed — keep the last row of each duplicate (latest wins)",
}
ERROR_OPTIONS = {
    "flag": "Import every row as it is in the file and list the problems in the report and Data quality",
    "block": "Stop the import until the file is corrected",
    "skip": "Import the valid rows and skip rows with errors",
}
DEFAULTS = {
    "ms": {"duplicates": "block", "errors": "flag", "similar": True, "enforce_in_forms": True,
           "required": ["activity_id", "name", "budget", "critical_value", "activity_status"]},
    "la": {"duplicates": "block", "errors": "flag", "similar": True, "enforce_in_forms": True,
           "required": ["activity_id", "name", "start", "finish", "status"]},
}

# Every check, each switched on or off on its own (System settings → Import & data rules).
#   level  stop    — stops the import (whatever “rows with errors” says)
#          error   — follows the “rows with errors” rule at import; refuses the save in forms
#          warning — shown, never stops an import or a save
#   where  import / form / both
#   setting — stored in that SystemSetting field (also read elsewhere); otherwise in import_rules[kind]["checks"]
RULES = [
    {"id": "readable", "kinds": ["ms", "la"], "level": "error", "where": "import", "default": True,
     "label": "Readable dates and numbers",
     "help": "A cell that is not a real date or number (e.g. “00:00:00”, “31-Feb-26”, “n/a”) is reported. When off, such a cell is read as empty."},
    {"id": "date_range", "kinds": ["ms", "la"], "level": "error", "where": "both", "default": True,
     "label": "Dates between 2000 and 2100", "help": "Catches typing slips such as 2062 for 2026."},
    {"id": "finish_after_start", "kinds": ["ms", "la"], "level": "error", "where": "both", "default": True,
     "label": "Finish not before Start", "help": "The finish date of an activity is on or after its start date."},
    {"id": "no_negative", "kinds": ["ms", "la"], "level": "error", "where": "both", "default": True,
     "label": "No negative amounts", "help": "Budgeted total cost and other amounts cannot be negative. Critical (the total float) may be."},
    {"id": "activity_status", "kinds": ["ms", "la"], "level": "warning", "where": "both", "default": True,
     "label": "Known activity status", "help": "Activity Status is Not Started, In Progress or Completed."},
    {"id": "actual_dates", "kinds": ["ms"], "level": "warning", "where": "both", "default": True,
     "label": "Actual dates match the activity status", "help": "Completed with a finish that is not actual, or Not Started with an actual start."},
    {"id": "similar", "kinds": ["ms", "la"], "level": "warning", "where": "import", "default": True,
     "label": "Same activity under two codes", "help": "Different Activity IDs with the same name and dates — inside the file and against the stored activities."},
    {"id": "readiness_values", "kinds": ["la"], "level": "warning", "where": "both", "default": True,
     "label": "Known readiness status", "help": "Readiness Status is No Issue, Controlled or Uncontrolled."},
    {"id": "no_issue_ticked", "kinds": ["la"], "level": "warning", "where": "import", "default": True,
     "label": "No constraint ticked on a No Issue activity", "help": "A No Issue activity in the file has a constraint ticked."},
    {"id": "remarks_action_date", "kinds": ["la"], "level": "stop", "where": "import", "default": False, "setting": "la_require_remarks_action_date",
     "label": "Remarks and action date for every constraint ticked on a Controlled or Uncontrolled activity",
     "help": "4-week and 4-month look-aheads: nothing is imported until each ticked constraint has its own “Remarks for …” and “Action date for …”."},
    {"id": "data_date", "kinds": ["la"], "level": "stop", "where": "import", "default": True, "setting": "la_4m_data_date_check",
     "label": "4-month look-ahead: data date, and every constraint action date on or after it",
     "help": "The data date is entered on the import screen; a ticked constraint whose action date is before it stops the import."},
    {"id": "constraint_remarks_date", "kinds": ["la"], "level": "warning", "where": "import", "default": True,
     "label": "Each ticked constraint has its own remarks and action date",
     "help": "Lists, as warnings, the ticked constraints whose “Remarks for …” or “Action date for …” is empty — when the check that stops the import is off."},
    {"id": "action_before_start", "kinds": ["la"], "level": "warning", "where": "both", "default": False,
     "label": "Constraint action date not after the activity Start",
     "help": "For activities not started: the constraint should be cleared before the work starts (Last Planner® make-ready)."},
    {"id": "no_issue_form", "kinds": ["la"], "level": "error", "where": "form", "default": True, "setting": "block_no_issue_constraints",
     "label": "Refuse No Issue while a constraint is ticked", "help": "In the activity form: readiness No Issue cannot be saved with a constraint ticked."},
    {"id": "form_action_dates", "kinds": ["la"], "level": "error", "where": "form", "default": False, "setting": "require_action_dates",
     "label": "Action date for every ticked constraint", "help": "In the activity form: each ticked constraint needs its action date before the PCM submits or the PD updates."},
]
RULE = {x["id"]: x for x in RULES}
LEVELS = {"stop": "Stops the import", "error": "Error", "warning": "Warning"}
# checks that the former “date & value checks” switch (≤ 6.3) turned off together
_LEGACY_DATE = {"finish_after_start", "activity_status", "actual_dates", "readiness_values", "no_issue_ticked"}


def checks(kind, stored=None, setting=None):
    """{rule id: on/off} for the rules of this kind."""
    from .models import SystemSetting
    setting = setting or SystemSetting.get()
    stored = stored if stored is not None else (setting.import_rules or {}).get(kind, {})
    saved = stored.get("checks") if isinstance(stored.get("checks"), dict) else {}
    out = {}
    for x in RULES:
        if kind not in x["kinds"]:
            continue
        if x.get("setting"):
            on = bool(getattr(setting, x["setting"]))
        elif x["id"] in saved:
            on = bool(saved[x["id"]])
        elif x["id"] == "similar" and "similar" in stored:
            on = bool(stored["similar"])
        elif x["id"] in _LEGACY_DATE and stored.get("date_checks") is False:
            on = False
        else:
            on = x["default"]
        out[x["id"]] = on
    return out


def enabled(kind):
    return {k for k, v in checks(kind).items() if v}
MAX_ISSUES = 1000
DATE_MIN, DATE_MAX = dt.date(2000, 1, 1), dt.date(2100, 12, 31)


def fields(kind):
    """{key: (label, type)} for every field a file of this kind may contain. Types: text, list, date, money, num."""
    from apps.lookahead.services import LA_FIELDS, MS_FIELDS
    return {k: (f[0], f[2]) for k, f in (MS_FIELDS if kind == "ms" else LA_FIELDS).items()}


def lookup_keys(kind):
    """{field: lookup list key} for the fields whose values come from an agreed list (Reference data → Lookup lists)."""
    from apps.lookahead.services import LA_FIELDS, MS_FIELDS
    src = MS_FIELDS if kind == "ms" else LA_FIELDS
    return {k: f[1] for k, f in src.items() if isinstance(f[1], str) and f[1]}


def rules(kind):
    from .models import SystemSetting
    stored = (SystemSetting.get().import_rules or {}).get(kind, {})
    r = {**DEFAULTS[kind], **{k: v for k, v in stored.items() if k in DEFAULTS[kind]}}
    F = fields(kind)
    r["required"] = sorted({k for k in r["required"] if k in F} | LOCKED[kind], key=list(F).index)
    r["checks"] = checks(kind, stored)
    r["similar"] = r["checks"]["similar"]
    if r["duplicates"] not in DUPLICATE_OPTIONS or r["duplicates"] == "sum":
        r["duplicates"] = "block"
    if r["errors"] not in ERROR_OPTIONS:
        r["errors"] = "flag"
    return r


def all_rules():
    return {k: rules(k) for k in KINDS}


def catalog():
    """Everything the settings screen needs to edit the rules."""
    out = {}
    for kind, label in KINDS.items():
        r = rules(kind)
        out[kind] = {
            "label": label, "key": KEY[kind], "rules": r,
            "fields": [{"key": k, "label": f[0], "type": f[1], "locked": k in LOCKED[kind], "required": k in r["required"]} for k, f in fields(kind).items()],
            "duplicate_options": DUPLICATE_OPTIONS,
            "error_options": ERROR_OPTIONS,
            "check_rules": [{k: v for k, v in x.items() if k != "kinds"} for x in RULES if kind in x["kinds"]],
            "levels": LEVELS,
        }
    return out


def save_rules(data):
    """Validate and store rules posted by the settings screen; returns the merged rules."""
    from .models import SystemSetting
    s = SystemSetting.get()
    stored = dict(s.import_rules or {})
    for kind in KINDS:
        d = (data or {}).get(kind)
        if not isinstance(d, dict):
            continue
        F = fields(kind)
        cur = {**rules(kind)}
        if "duplicates" in d:
            if d["duplicates"] not in DUPLICATE_OPTIONS or d["duplicates"] == "sum":
                raise ValidationError(f"{KINDS[kind]}: choose a valid duplicate option.")
            cur["duplicates"] = d["duplicates"]
        if "errors" in d:
            if d["errors"] not in ERROR_OPTIONS:
                raise ValidationError(f"{KINDS[kind]}: choose what happens to rows with errors.")
            cur["errors"] = d["errors"]
        if "enforce_in_forms" in d:
            cur["enforce_in_forms"] = bool(d["enforce_in_forms"])
        if "checks" in d:
            if not isinstance(d["checks"], dict):
                raise ValidationError("Checks must be a list of rules switched on or off.")
            mine = {x["id"]: x for x in RULES if kind in x["kinds"]}
            unknown = [k for k in d["checks"] if k not in mine]
            if unknown:
                raise ValidationError(f"{KINDS[kind]}: unknown check(s) {', '.join(map(str, unknown))}.")
            ch = {**cur["checks"], **{k: bool(v) for k, v in d["checks"].items()}}
            for k, v in ch.items():
                if mine[k].get("setting"):
                    setattr(s, mine[k]["setting"], v)
            cur["checks"] = ch
            cur["similar"] = ch["similar"]
        cur.pop("date_checks", None)
        if "required" in d:
            if not isinstance(d["required"], list):
                raise ValidationError("Required fields must be a list.")
            unknown = [k for k in d["required"] if k not in F]
            if unknown:
                raise ValidationError(f"{KINDS[kind]}: unknown field(s) {', '.join(map(str, unknown))}.")
            cur["required"] = sorted(set(d["required"]) | LOCKED[kind], key=list(F).index)
        stored[kind] = cur
    s.import_rules = stored
    s.save()
    return all_rules()


# --------------------------------------------------------------------------- record checks
# Numbers that may legitimately be negative: “Critical” holds the P6 total float in days — negative float means the activity
# is already behind its required finish (and is critical).
SIGNED = {"critical_value"}


def fmt_d(d):
    return d.strftime("%d-%b-%Y") if d else ""


def _num(v):
    if v in (None, ""):
        return None
    return v if isinstance(v, Decimal) else to_dec(v, 3)


def check_record(kind, r, on=None, today=None, form=False):
    """Return [(field, level, message)] for one record dict. level: 'error' | 'warning'.
    on: the rule ids switched on (default: the stored rules); form: checking a form, not a file row."""
    today = today or timezone.localdate()
    on = enabled(kind) if on is None else on
    out = []
    F = fields(kind)

    def err(f, m):
        out.append((f, "error", m))

    def warn(f, m):
        out.append((f, "warning", m))

    for k, (label, t) in F.items():
        v = r.get(k)
        if "date_range" in on and t == "date" and isinstance(v, dt.date) and not (DATE_MIN <= v <= DATE_MAX):
            err(k, f"{label} {fmt_d(v)} is outside the accepted range (2000–2100).")
        if "no_negative" in on and t in ("money", "num"):
            n = _num(v)
            if n is not None and n < 0 and k not in SIGNED:
                err(k, f"{label} cannot be negative ({n:,.2f}).")
    s, f = r.get("start"), r.get("finish")
    if "finish_after_start" in on and s and f and f < s:
        err("finish", f"Finish {fmt_d(f)} is before Start {fmt_d(s)}.")
    st = r.get("activity_status")
    if "activity_status" in on and st and st not in ("Not Started", "In Progress", "Completed"):
        warn("activity_status", f"Activity status “{st}” is not Not Started, In Progress or Completed.")
    if kind == "ms":
        if "actual_dates" in on:
            if st == "Completed" and r.get("finish") and r.get("finish_actual") is False:
                warn("finish", "The activity is Completed but its finish is not an actual date.")
            if st == "Not Started" and r.get("start_actual"):
                warn("start", "The activity is Not Started but its start is an actual date.")
        return out
    rs = r.get("status")
    if "readiness_values" in on and rs and rs not in ("No Issue", "Controlled", "Uncontrolled"):
        warn("status", f"Readiness status “{rs}” is not No Issue, Controlled or Uncontrolled.")
    if "no_issue_ticked" in on and not form and rs == "No Issue" and any(r.get(k) for k in F if k.startswith("c_")):
        warn("status", "A constraint is ticked but the readiness status is No Issue.")
    if "action_before_start" in on and rs in ("Controlled", "Uncontrolled") and isinstance(s, dt.date) and st not in ("In Progress", "Completed"):
        from apps.lookahead.models import CLABEL
        for k in [f[2:] for f in F if f.startswith("c_")]:
            ad = r.get(f"d_{k}")
            if r.get(f"c_{k}") and isinstance(ad, dt.date) and ad > s:
                warn(f"d_{k}", f"Action date for {CLABEL[k]} {fmt_d(ad)} is after the activity Start {fmt_d(s)} — the constraint would be cleared after the work starts.")
    return out


def missing_required(kind, r, req):
    F = fields(kind)
    out = []
    for k in req:
        v = r.get(k)
        empty = v in (None, "") or (F[k][1] in ("money",) and v is None)
        if empty:
            out.append((k, "error", f"{F[k][0]} is required."))
    return out


# --------------------------------------------------------------------------- similar records
def similar_key(kind, r):
    """Content fingerprint used to spot the same record under two different codes."""
    if kind in ("ms", "la"):
        n = norm(r.get("name"))
        if not n:
            return None
        return (n, r.get("start"), r.get("finish")), f"Same name and dates: “{r.get('name')}”"
    return None


# --------------------------------------------------------------------------- analysis of a file (or of stored data)
def analyse(kind, rows, cfg, columns=None, existing=None, row_label="Row"):
    """Check incoming rows. rows: list of dicts with field values plus optional `_row` (Excel row) and `_bad` (unparseable fields).
    columns: set of field keys found in the file (None = stored data, column checks skipped).
    existing: list of dicts already stored (for similar-record matching against the database).
    Returns a JSON-safe report."""
    F, K = fields(kind), KEY[kind]
    today = timezone.localdate()
    on = {k for k, v in cfg["checks"].items() if v}
    report = {"kind": kind, "rules": {"duplicates": cfg["duplicates"], "errors": cfg["errors"], "similar": cfg["similar"],
                                      "checks_on": len(on), "checks_total": len(cfg["checks"])}, "required": cfg["required"],
              "rows": len(rows), "missing_columns": [], "duplicates": [], "duplicate_rows": 0, "similar": [], "issues": [],
              "error_rows": 0, "warning_rows": 0, "blocking": [], "truncated": False}
    if columns is not None:
        report["missing_columns"] = [F[k][0] for k in cfg["required"] if k not in columns]

    # exact duplicates of the key
    by_key = defaultdict(list)
    for i, r in enumerate(rows):
        by_key[str(r.get(K) or "").strip()].append(i)
    for k, idx in by_key.items():
        if k and len(idx) > 1:
            report["duplicates"].append({"key": k, "rows": [rows[i].get("_row") for i in idx], "count": len(idx),
                                         "differs": sorted({F[f][0] for f in F if f != K and len({str(rows[i].get(f) or "") for i in idx}) > 1})[:6]})
            report["duplicate_rows"] += len(idx) - 1

    # validation
    err_rows, warn_rows = set(), set()
    for i, r in enumerate(rows):
        probs = []
        for f in (r.get("_bad", []) if "readable" in on else []):
            t = F[f][1]
            probs.append((f, "error", f"“{r.get('_raw', {}).get(f, '')}” is not a valid {'date' if t == 'date' else 'number'} for {F[f][0]}."))
        probs += missing_required(kind, r, [k for k in cfg["required"] if columns is None or k in columns])
        probs += check_record(kind, r, on, today)
        for f, lvl, msg in probs:
            (err_rows if lvl == "error" else warn_rows).add(i)
            if len(report["issues"]) < MAX_ISSUES:
                report["issues"].append({"row": r.get("_row"), "key": str(r.get(K) or ""), "field": f, "label": F.get(f, (f,))[0], "level": lvl, "message": msg})
            else:
                report["truncated"] = True
    report["error_rows"], report["warning_rows"] = len(err_rows), len(warn_rows - err_rows)
    report["_error_idx"] = err_rows

    # similar records (same content, different code) — inside the file and against stored data
    if cfg["similar"]:
        groups = defaultdict(list)
        for r in rows:
            s = similar_key(kind, r)
            if s:
                groups[s[0]].append((str(r.get(K)), r.get("_row"), s[1], False))
        keys_in_file = set(by_key)
        for r in existing or []:
            s = similar_key(kind, r)
            if s and s[0] in groups and str(r.get(K)) not in keys_in_file:
                groups[s[0]].append((str(r.get(K)), None, s[1], True))
        for g in groups.values():
            codes = {c for c, *_ in g}
            if len(codes) > 1:
                report["similar"].append({"keys": sorted(codes), "rows": [x[1] for x in g if x[1]], "reason": g[0][2], "existing": [x[0] for x in g if x[3]]})
        report["similar"] = report["similar"][:300]

    # what will happen
    if report["missing_columns"]:
        report["blocking"].append(f"Required column{'s' if len(report['missing_columns']) > 1 else ''} not found in the file: {', '.join(report['missing_columns'])}.")
    if report["duplicates"] and cfg["duplicates"] == "block":
        n = len(report["duplicates"])
        report["blocking"].append(f"{n} {F[K][0]}{'s appear' if n > 1 else ' appears'} more than once and duplicates are not allowed.")
    if report["error_rows"] and cfg["errors"] == "block":
        report["blocking"].append(f"{report['error_rows']} row{'s have' if report['error_rows'] > 1 else ' has'} errors (missing required values, invalid or inconsistent dates/numbers).")
    skipped_dup = report["duplicate_rows"] if cfg["duplicates"] in ("first", "last", "sum") else 0
    skipped_err = report["error_rows"] if cfg["errors"] == "skip" else 0
    report["will_skip"] = skipped_dup + skipped_err
    report["will_import"] = max(0, len(rows) - report["will_skip"]) if not report["blocking"] else 0
    _profile(kind, rows, columns, report)
    return report


def _hk(v):
    import re
    return re.sub(r"[^0-9a-z\u0600-\u06ff]+", "", str(v or "").lower())


def _profile(kind, rows, columns, report):
    """Completeness per column, values outside the agreed lists, spelling variants, and an overall quality score."""
    F = fields(kind)
    n = len(rows)
    keys = [k for k in F if columns is None or k in columns]
    report["completeness"] = [{"field": k, "label": F[k][0], "filled": sum(1 for r in rows if r.get(k) not in (None, "")),
                               "pct": round(100 * sum(1 for r in rows if r.get(k) not in (None, "")) / n) if n else 0,
                               "required": k in report["required"]} for k in keys]
    # values of list fields: new to the agreed list, or the same word spelt differently
    new_values, variants = [], []
    try:
        from .models import LookupValue
        lk = lookup_keys(kind)
        agreed = defaultdict(set)
        for key, val in LookupValue.objects.filter(list__key__in=set(lk.values()), is_active=True).values_list("list__key", "value"):
            agreed[key].add(val.strip())
    except Exception:   # noqa: BLE001 — profiling never stops a check
        lk, agreed = {}, {}
    # categorical columns without an agreed list: only spelling variants are checked
    cat = {k: None for k in ("wbs_major", "wbs_sub", "activity_status") if k in F and k not in lk}
    for k, lkey in {**lk, **cat}.items():
        if k not in keys:
            continue
        counts = defaultdict(int)
        for r in rows:
            v = r.get(k)
            if isinstance(v, str) and v.strip():
                counts[v.strip()] += 1
        if not counts:
            continue
        fresh = sorted(v for v in counts if v not in agreed.get(lkey, set())) if lkey else []
        if fresh and agreed.get(lkey):
            new_values.append({"field": k, "label": F[k][0], "values": [{"value": v, "rows": counts[v]} for v in fresh[:30]], "more": max(0, len(fresh) - 30)})
        by = defaultdict(set)
        for v in list(counts) + list(agreed.get(lkey, set())):
            by[_hk(v)].add(v)
        for spell in by.values():
            if len(spell) > 1 and any(v in counts for v in spell):
                variants.append({"field": k, "label": F[k][0], "values": [{"value": v, "rows": counts.get(v, 0), "agreed": v in agreed.get(lkey, set())} for v in sorted(spell)]})
    report["new_values"], report["variants"] = new_values, variants[:100]
    # score: share of rows with no error and no duplicate, reduced when required columns are missing
    clean = max(0, n - report["error_rows"] - report["duplicate_rows"])
    score = round(100 * clean / n) if n else 100
    if report["missing_columns"]:
        score = min(score, 40)
    report["score"] = score
    report["grade"] = "Excellent" if score >= 95 else "Good" if score >= 85 else "Needs attention" if score >= 70 else "Poor"


def apply(kind, rows, cfg, report, sum_fields=()):
    """Return the rows to import according to the rules (duplicates collapsed, error rows skipped)."""
    K = KEY[kind]
    err = report.get("_error_idx", set())
    keep = [r for i, r in enumerate(rows) if not (cfg["errors"] == "skip" and i in err)]
    out, pos = [], {}
    for r in keep:
        k = str(r.get(K) or "").strip()
        if k not in pos:
            pos[k] = len(out)
            out.append(dict(r))
            continue
        if cfg["duplicates"] == "last":
            out[pos[k]] = dict(r)
        elif cfg["duplicates"] == "sum":
            o = out[pos[k]]
            for f in sum_fields:
                o[f] = (o.get(f) or 0) + (r.get(f) or 0)
            if r.get("start") and (not o.get("start") or r["start"] < o["start"]):
                o["start"] = r["start"]
            if r.get("finish") and (not o.get("finish") or r["finish"] > o["finish"]):
                o["finish"] = r["finish"]
        # "first": keep what is there
    return out


def public(report):
    """Drop internal keys before returning or storing a report."""
    return {k: v for k, v in report.items() if not k.startswith("_")}


class ImportBlocked(Exception):
    """Raised when the rules stop an import; the API returns 400 with the full report so the screen can show it."""

    def __init__(self, message, report):
        super().__init__(message)
        self.message, self.report = message, report


def blocking_error(report):
    msg = " ".join(report["blocking"]) + " Nothing was imported — review the file report, correct the file and try again."
    return ImportBlocked(msg, public(report))


def form_errors(kind, values, cfg=None, required_only=None):
    """Validate a record saved from a form. Returns (errors {field: [msg]}, warnings [msg])."""
    cfg = cfg or rules(kind)
    req = required_only if required_only is not None else (cfg["required"] if cfg["enforce_in_forms"] else LOCKED[kind])
    probs = missing_required(kind, values, req) + check_record(kind, values, {k for k, v in cfg["checks"].items() if v}, form=True)
    errors = defaultdict(list)
    warnings = []
    for f, lvl, msg in probs:
        if lvl == "error":
            errors[f].append(msg)
        else:
            warnings.append(msg)
    return dict(errors), warnings


def bad_value(ftype, raw):
    if raw in (None, "") or (isinstance(raw, str) and raw.strip() in ("", "-")):
        return False
    if ftype == "date":
        return to_date(raw) is None
    if ftype in ("money", "num"):
        return to_dec(raw) is None
    return False
