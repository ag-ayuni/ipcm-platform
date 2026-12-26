"""Small helpers shared by every Excel importer and report."""
import datetime as dt
import re
import unicodedata
from decimal import Decimal, InvalidOperation

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def norm(s):
    return re.sub(r"\s+", " ", str(s or "").strip().lower())


def to_date(v):
    if v is None or v == "":
        return None
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    if isinstance(v, (int, float)) and 20000 < v < 80000:  # Excel serial
        return dt.date(1899, 12, 30) + dt.timedelta(days=int(v))
    s = re.sub(r"\s*\*$", "", str(v).strip())  # P6 marks dates set by a schedule constraint with "*"
    s = re.sub(r"\s*A$", "", s)  # and actual dates with " A"
    m = re.match(r"^(\d{1,2})[-\s]([A-Za-z]{3})[A-Za-z]*[-\s](\d{2,4})$", s)
    if m:
        y, mon = int(m.group(3)), MONTHS.get(m.group(2).lower())
        if not mon:
            return None
        try:
            return dt.date(y + 2000 if y < 100 else y, mon, int(m.group(1)))
        except ValueError:  # e.g. 31-Feb-26
            return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S"):
        try:
            return dt.datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


def to_dec(v, places=2):
    if v in (None, ""):
        return None
    if isinstance(v, bool):
        return None
    s = str(v).strip().replace(",", "").replace("SAR", "").replace(" ", "")
    if s in ("", "-"):
        return None
    if s.startswith("(") and s.endswith(")"):  # accounting negative
        s = "-" + s[1:-1]
    try:
        d = Decimal(s)
        return round(d, places) if d.is_finite() else None
    except (InvalidOperation, ValueError):
        return None


def to_text(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip()


MAX_UNCOMPRESSED = 300 * 1024 * 1024   # zip-bomb guard
MAX_ENTRIES = 5000


def open_workbook(file_obj):
    """Validate an uploaded workbook before parsing (OWASP A05/A08): size, real XLSX (zip) signature,
    no macros executed (openpyxl never runs them), bounded decompressed size and entry count."""
    import zipfile

    from django.conf import settings
    from django.core.exceptions import ValidationError

    size = getattr(file_obj, "size", None)
    if size is not None and size > settings.MAX_UPLOAD_MB * 1024 * 1024:
        raise ValidationError(f"The file is larger than {settings.MAX_UPLOAD_MB} MB.")
    head = file_obj.read(4)
    file_obj.seek(0)
    if head != b"PK\x03\x04":
        raise ValidationError("That file is not a valid Excel workbook (.xlsx).")
    try:
        with zipfile.ZipFile(file_obj) as z:
            infos = z.infolist()
            if len(infos) > MAX_ENTRIES or sum(i.file_size for i in infos) > MAX_UNCOMPRESSED:
                raise ValidationError("The workbook is too large to process.")
            if "[Content_Types].xml" not in z.namelist():
                raise ValidationError("That file is not a valid Excel workbook (.xlsx).")
    except zipfile.BadZipFile:
        raise ValidationError("That file is not a valid Excel workbook (.xlsx).")
    file_obj.seek(0)
    hidden = hidden_parts(file_obj)
    file_obj.seek(0)
    wb = load_workbook(file_obj, data_only=True, read_only=True)
    wb.ipcm_hidden = hidden
    return wb


def hidden_parts(file_obj):
    """Hidden sheets and hidden columns of an .xlsx, read from its XML (openpyxl's fast reader does not expose them).
    Returns {"sheets": {name, …}, "cols": {sheet name: {0-based column index, …}}}. A column counts as hidden when Excel
    marks it hidden or its width is 0."""
    import posixpath
    import zipfile
    from xml.etree.ElementTree import ParseError  # nosec B405 — exception type only; parsing goes through defusedxml below

    from defusedxml import ElementTree as ET   # no entity expansion / external entities from uploaded files (XXE, billion laughs)
    from defusedxml.common import DefusedXmlException

    NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    RID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
    out = {"sheets": set(), "cols": {}}
    try:
        with zipfile.ZipFile(file_obj) as z:
            wbx = ET.fromstring(z.read("xl/workbook.xml"))
            rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
            target = {r.get("Id"): r.get("Target") for r in rels}
            for sh in wbx.iterfind("m:sheets/m:sheet", NS):
                name = sh.get("name")
                if sh.get("state") in ("hidden", "veryHidden"):
                    out["sheets"].add(name)
                t = target.get(sh.get(RID)) or ""
                path = t.lstrip("/") if t.startswith("/") else posixpath.normpath(posixpath.join("xl", t))
                if path not in z.namelist():
                    continue
                head = b""
                with z.open(path) as f:   # <cols> comes before <sheetData>: read only the start of the sheet
                    while b"<sheetData" not in head and len(head) < 4_000_000:
                        chunk = f.read(65536)
                        if not chunk:
                            break
                        head += chunk
                cols = set()
                for m in re.finditer(rb"<(?:\w+:)?col\b([^>]*)/?>", head.split(b"<sheetData")[0]):
                    attrs = dict(re.findall(rb'(\w+)="([^"]*)"', m.group(1)))
                    hid = attrs.get(b"hidden") in (b"1", b"true")
                    try:
                        hid = hid or (attrs.get(b"width") is not None and float(attrs[b"width"]) == 0)
                        lo, hi = int(attrs.get(b"min", 0)), int(attrs.get(b"max", 0))
                    except ValueError:
                        continue
                    if hid and 0 < lo <= hi:
                        cols.update(range(lo - 1, min(hi, 16384)))
                if cols:
                    out["cols"][name] = cols
    except (KeyError, ParseError, DefusedXmlException, zipfile.BadZipFile):
        pass
    return out


def visibility(wb):
    """(hidden sheet names, {sheet: hidden column indexes}) to ignore, following System settings → Excel imports."""
    from apps.core.models import SystemSetting
    s, h = SystemSetting.get(), getattr(wb, "ipcm_hidden", None) or {"sheets": set(), "cols": {}}
    return (h["sheets"] if s.import_skip_hidden_sheets else set()), (h["cols"] if s.import_skip_hidden_columns else {})


def visible_row(row, hidden_cols):
    """The row with the cells of hidden columns blanked, so they are never matched or read."""
    return [None if i in hidden_cols else c for i, c in enumerate(row or [])] if hidden_cols else list(row or [])


_FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def safe_cell(v):
    """Neutralise spreadsheet formula injection (CSV/Excel injection) in exported text."""
    if isinstance(v, str) and v.startswith(_FORMULA_START):
        return "'" + v
    return v


def hkey(s):
    """Header key used to match column names: case, spaces, line breaks, non-breaking spaces, dashes, brackets and other
    punctuation are ignored (“Sub-Wbs”, “SUB WBS” and “Sub  WBS ” all match “Sub-WBS”). Column order never matters."""
    s = unicodedata.normalize("NFKC", str(s or "")).lower()
    return re.sub(r"[^0-9a-z&\u0600-\u06ff]+", "", s)


def _alias_keys(fields):
    return {k: {hkey(a) for a in f[3]} | {hkey(f[0])} for k, f in fields.items()}


def find_header(rows, wanted, max_scan=30):
    """Index of the first row containing a cell that matches one of the `wanted` header names."""
    w = {hkey(x) for x in wanted}
    for i, r in enumerate(rows[:max_scan]):
        if any(hkey(c) in w for c in (r or [])):
            return i
    return -1


def map_columns(header, fields):
    """fields: {key: (label, list, type, [aliases])} -> {key: column index}, matched by header name in any order. A header
    that appears twice is given, in file order, to the fields that share it."""
    keys, used, col = [hkey(c) for c in header], set(), {}
    for k, ak in _alias_keys(fields).items():
        for i, h in enumerate(keys):
            if i not in used and h and h in ak:
                col[k], _ = i, used.add(i)
                break
    return col


def best_sheet(wb, fields, anchor, max_scan=30, avoid=None, prefer=None, required=None):
    """Pick the sheet and header row that match the most expected columns (the anchor column must be among them), so a
    workbook with extra sheets — a raw P6 export, notes, a pivot — still imports from the right one, whatever the sheet
    order or the row the headers start on. Hidden sheets and hidden columns are ignored when System settings → Excel
    imports says so. `avoid`: field key whose presence makes a sheet a poorer match (e.g. a look-ahead sheet, i.e. one
    whose column has values, when importing a master schedule).
    `prefer`: the sheet to use when it qualifies (chosen by the user when several sheets qualify). `required`: field keys a
    sheet must have to be listed as a candidate.
    Returns (sheet name, rows, header row index, column map, sheets checked, info) — in `rows` the header row has hidden
    columns blanked; info = {"ignored_sheets": [...], "ignored_columns": [...], "candidates": [{"sheet", "rows"}, …]}."""
    hidden_sheets, hidden_cols = visibility(wb)
    best, checked, skipped, cands = None, [], [], {}
    for ws in wb.worksheets:
        if ws.title in hidden_sheets:
            skipped.append(ws.title)
            continue
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
        checked.append(ws.title)
        hc = hidden_cols.get(ws.title, set())
        for i, r in enumerate(rows[:max_scan]):
            if not r:
                continue
            col = map_columns(visible_row(r, hc), fields)
            if anchor not in col:
                continue
            filled = avoid in col and any(col[avoid] < len(x) and x[col[avoid]] not in (None, "") for x in rows[i + 1:] if x)
            score = len(col) - (100 if avoid and filled else 0)
            if (not required or all(k in col for k in required)) and ws.title not in cands:
                cands[ws.title] = sum(1 for x in rows[i + 1:] if x and col[anchor] < len(x) and x[col[anchor]] not in (None, ""))
            if prefer and ws.title == prefer:
                score += 1000
            if best is None or score > best[0]:
                best = (score, ws.title, rows, i, col, hc)
    info = {"ignored_sheets": skipped, "ignored_columns": [], "candidates": [{"sheet": k, "rows": v} for k, v in cands.items()]}
    if best is None:
        return None, None, -1, {}, checked, info
    _, name, rows, hr, col, hc = best
    info["ignored_columns"] = [str(rows[hr][i]).strip() for i in sorted(hc) if i < len(rows[hr]) and rows[hr][i] not in (None, "")]
    rows[hr] = visible_row(rows[hr], hc)
    info["unrecognised_columns"] = unrecognised(rows[hr], col, fields)
    return name, rows, hr, col, checked, info


def unrecognised(header, col, fields):
    """Visible header cells that match no expected column, each with the closest expected name not yet found
    (e.g. “Readines Status” → “Readiness Status”), so a misspelt header is caught before importing."""
    import difflib
    used = set(col.values())
    names = {}
    for k, f in fields.items():
        if k not in col:
            for a in [f[0], *f[3]]:
                names.setdefault(hkey(a), f[0])
    out = []
    for i, c in enumerate(header):
        if i in used or c in (None, "") or not hkey(c):
            continue
        m = difflib.get_close_matches(hkey(c), list(names), n=1, cutoff=0.8)
        out.append({"header": str(c).strip()[:80], "suggest": names[m[0]] if m else None})
    return out[:40]


# --- writing ----------------------------------------------------------------
HEAD_FILL = PatternFill("solid", fgColor="1F3A68")
HEAD_FONT = Font(bold=True, color="FFFFFF")


def write_table(ws, headers, rows, start_row=1, widths=None, date_cols=(), money_cols=()):
    """money_cols hold SAR amounts; they are written in the display currency and their headers say so."""
    cur = None
    if money_cols:
        from .currency import conv, setting
        cur = setting()
        headers = [str(h).replace("(SAR)", f"({cur[0]})") if j in money_cols and "(SAR)" in str(h) else (f"{h} ({cur[0]})" if j in money_cols and "(" not in str(h) else h)
                   for j, h in enumerate(headers)]
        rows = [[conv(v, cur) if j in money_cols and isinstance(v, (int, float, Decimal)) and not isinstance(v, bool) else v for j, v in enumerate(r)] for r in rows]
    for j, h in enumerate(headers, 1):
        c = ws.cell(row=start_row, column=j, value=h)
        c.fill, c.font = HEAD_FILL, HEAD_FONT
        c.alignment = Alignment(vertical="center", wrap_text=True)
    for i, r in enumerate(rows, start_row + 1):
        for j, v in enumerate(r, 1):
            c = ws.cell(row=i, column=j, value=float(v) if isinstance(v, Decimal) else safe_cell(v))
            if j - 1 in date_cols:
                c.number_format = "dd-mmm-yy"
            elif j - 1 in money_cols:
                c.number_format = "#,##0.00"
    for j, h in enumerate(headers, 1):
        ws.column_dimensions[get_column_letter(j)].width = (widths or {}).get(j - 1, max(12, min(45, len(str(h)) + 4)))
    ws.freeze_panes = ws.cell(row=start_row + 1, column=1)
    ws.auto_filter.ref = f"A{start_row}:{get_column_letter(len(headers))}{start_row + max(1, len(rows))}"
