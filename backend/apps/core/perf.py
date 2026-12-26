"""Read caching for the heavy, read-mostly endpoints (look-ahead summaries, Constraints Management, statistics, bells).

* Every successful change (POST/PUT/PATCH/DELETE answered < 400) and every import or synchronisation command bumps one
  data revision number (DataRevision, in PostgreSQL — shared by every process and instance). A cached answer is used only
  while the revision it was computed at is current, so nobody sees data older than the last change; entries also expire
  after CACHE_TTL seconds (dates such as "overdue" move with the clock).
* The key holds the path, the query string, the revision and *who may see what*: the person's role on the project
  (people with the same role share an entry) or, for personal lists, the person.
* The rendered JSON is kept both plain and gzip-compressed, so a cache hit costs one tiny query and no serialisation.
"""
import gzip
import hashlib
import random
import time
from functools import wraps

from django.conf import settings
from django.core.cache import caches
from django.db.models import F
from django.http import HttpResponse

CACHE_TTL = 300          # after this (±20 %, so refreshes spread out), one request refreshes the answer; others keep the cached one
STALE_MAX = 900          # kept at most this long


def cache():
    return caches["ipcm"]


def revision():
    from .models import DataRevision
    r = DataRevision.objects.filter(pk=1).values_list("rev", flat=True).first()
    if r is None:
        DataRevision.objects.get_or_create(pk=1)
        return 0
    return r


def bump():
    """Something changed: every cached answer becomes stale."""
    from .models import DataRevision
    if not DataRevision.objects.filter(pk=1).update(rev=F("rev") + 1):
        DataRevision.objects.get_or_create(pk=1, defaults={"rev": 1})


def _who(request, kwargs, by):
    u = request.user
    if by == "all":
        return "all"
    if by == "user":
        return f"u{u.pk}"
    pid = kwargs.get("project_id")
    if pid is None or str(pid) == "0":                     # portfolio: depends on the projects the person sees
        return f"u{u.pk}"
    from apps.accounts.models import ProjectMembership
    m = ProjectMembership.objects.filter(user_id=u.pk, project_id=pid).values_list("role", flat=True).first()
    return f"p{pid}:{m}" if m else f"p{pid}:g{u.global_role}:{int(u.is_superuser)}"


def _store(view, request, args, kwargs, key, rev):
    resp = view(request, *args, **kwargs)
    if getattr(resp, "status_code", 500) != 200 or not hasattr(resp, "data"):
        return resp, None
    from rest_framework.renderers import JSONRenderer
    body = JSONRenderer().render(resp.data)
    big = len(body) > 1024                 # large answers are kept compressed only (memory); small ones plain
    spread = random.uniform(-0.2, 0.2) * CACHE_TTL  # nosec B311 — spreads cache refreshes over time; not a security use
    hit = {"rev": rev, "at": time.monotonic() + spread, "ct": "application/json",
           "body": None if big else body, "gz": gzip.compress(body, 6) if big else None}
    cache().set(key, hit, STALE_MAX)
    return resp, hit


def cached(by="role", ttl=None):
    """Decorate a GET view (inside @api_view, so authentication has run). by = "role" (shared by a role on the project), "user", or "all".

    Same data revision and younger than the TTL → served at once. Same revision but older → served at once while ONE request
    refreshes it (the data has not changed; only clock-based figures may move). New revision → recomputed by one request;
    others wait for it a few seconds instead of all recomputing together (no stampede)."""
    def deco(view):
        @wraps(view)
        def inner(request, *args, **kwargs):
            if request.method != "GET" or not getattr(settings, "IPCM_READ_CACHE", True):
                return view(request, *args, **kwargs)
            raw = f"{request.path}?{request.META.get('QUERY_STRING', '')}|{_who(request, kwargs, by)}"
            key = "ipcm:r:" + hashlib.sha256(raw.encode()).hexdigest()
            rev = revision()
            hit = cache().get(key)
            if hit is not None and hit["rev"] == rev:
                if time.monotonic() - hit["at"] > (ttl or CACHE_TTL) and cache().add(key + ":lock", 1, 30):
                    try:
                        resp, fresh = _store(view, request, args, kwargs, key, rev)
                        hit = fresh or hit
                    finally:
                        cache().delete(key + ":lock")
            else:
                hit = None
                if not cache().add(key + ":lock", 1, 30):       # someone is computing this answer: wait for it briefly
                    for _ in range(200):                          # up to 10 s, checking every 50 ms
                        time.sleep(0.05)
                        h = cache().get(key)
                        if h is not None and h["rev"] == rev:
                            hit = h
                            break
                if hit is None:
                    try:
                        resp, hit = _store(view, request, args, kwargs, key, rev)
                    finally:
                        cache().delete(key + ":lock")
                    if hit is None:
                        return resp
            if "gzip" in request.META.get("HTTP_ACCEPT_ENCODING", "") and hit["gz"]:
                out = HttpResponse(hit["gz"], content_type=hit["ct"])
                out["Content-Encoding"] = "gzip"
            else:
                out = HttpResponse(hit["body"] if hit["body"] is not None else gzip.decompress(hit["gz"]), content_type=hit["ct"])
            out["Vary"] = "Accept-Encoding, Authorization"
            out["Cache-Control"] = "private, no-cache"
            return out
        return inner
    return deco
