"""Departments — configurable by administrators (Reference data → Departments): add, rename (everywhere it is used),
deactivate, reorder, other names (aliases), people and the constraint columns they receive.

* Stored as the values of the Responsible department lookup (key ``action_by``); ``aliases`` holds other names that mean the
  same department in files and forms (e.g. Engineering → Technical).
* ``column_map()`` — constraint column → responsible department: the default named by the column header, changed by the
  administrator (SystemSetting.department_map).
* Which roles work for a department is set on the role (Role.department_scope): *member* — one department per project
  membership (Site Department); *head_office* — one department across projects (Focal Point, Head of Department).
"""
import threading
import time

from django.conf import settings

ALIASES = {"engineering": "Technical", "pm": "Project Management", "contractual & commercial": "Commercial", "contractual and commercial": "Commercial",
           "construction": "Construction Management", "project management (pm)": "Project Management"}     # defaults before 6.15 (kept as a fallback)
NO_DEPARTMENT = ("", "Not assigned", "Multiple parties")
_cache = {"at": 0.0, "data": None}
_lock = threading.Lock()


def invalidate():
    with _lock:
        _cache["at"], _cache["data"] = 0.0, None


def _data():
    now = time.monotonic()
    with _lock:
        if _cache["data"] is not None and now - _cache["at"] < getattr(settings, "IPCM_CACHE_SECONDS", 30):
            return _cache["data"]
    from .models import LookupValue
    rows = list(LookupValue.objects.filter(list__key="action_by").order_by("sort_order", "value").values("value", "is_active", "aliases"))
    alias = dict(ALIASES)
    for r in rows:
        for a in r["aliases"] or []:
            alias[str(a).strip().lower()] = r["value"]
    for r in rows:
        alias[r["value"].lower()] = r["value"]
    d = {"active": [r["value"] for r in rows if r["is_active"]], "all": [r["value"] for r in rows], "alias": alias}
    with _lock:
        _cache["data"], _cache["at"] = d, now
    return d


def departments(active_only=True):
    d = _data()
    return list(d["active"] if active_only else d["all"])


def normalize(v):
    """The department a name means: itself, or the department it is an alias of (case-insensitive)."""
    v = (v or "").strip()
    return _data()["alias"].get(v.lower(), v) if v else v


def defaults():
    from apps.lookahead.models import COWNER
    return dict(COWNER)


def column_map():
    from .models import SystemSetting
    m = defaults()
    saved = SystemSetting.get().department_map or {}
    m.update({k: v for k, v in saved.items() if k in m and v})
    return m


def for_column(k):
    return column_map().get(k, "")
