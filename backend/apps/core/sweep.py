"""Scheduled sweep (6.14): automatic No Issue confirmation after 24 hours, overdue look-ahead confirmations, constraint reminders
(7 days / 1 day before) and one-day-overdue escalation notices. Idempotent — each notice is sent once.

It runs by itself: after a request, at most every IPCM_SWEEP_SECONDS (default 300) per process, in a background thread; a database
row lock makes sure only one process runs it at a time. On Render it can also run as a cron job: `python manage.py run_sweep`.
"""
import logging
import threading
import time

from django.conf import settings
from django.db import close_old_connections, connection, transaction
from django.utils import timezone

log = logging.getLogger("ipcm")
_last = {"at": 0.0}
_lock = threading.Lock()


def run(force=False):
    """Run the sweep once (skipped if another process ran it within the interval, unless force). Returns the result or None."""
    from .models import SweepState
    every = getattr(settings, "IPCM_SWEEP_SECONDS", 300)
    with transaction.atomic():
        st = SweepState.objects.select_for_update(skip_locked=True).filter(pk=1).first()
        if st is None:
            st, _ = SweepState.objects.get_or_create(pk=1)
            st = SweepState.objects.select_for_update(skip_locked=True).filter(pk=1).first()
            if st is None:
                return None
        now = timezone.now()
        if not force and st.last_run and (now - st.last_run).total_seconds() < every:
            return None
        from apps.controls.workflow import reminders
        from apps.lookahead.noissue import auto_confirm, lookahead_overdue
        from apps.controls.tasks import reminders as task_reminders
        res = {"auto_confirmed": auto_confirm(now), "lookahead_overdue": lookahead_overdue(now), **reminders(timezone.localdate()),
               "task_notices": task_reminders(timezone.localdate())}
        st.last_run, st.last_result = now, res
        st.save()
    if res.get("auto_confirmed"):
        from .perf import bump
        bump()
    return res


def _thread():
    try:
        close_old_connections()
        run()
    except Exception:      # noqa: BLE001 — a failed sweep is retried at the next interval
        log.exception("scheduled sweep failed")
    finally:
        connection.close()


def maybe_start():
    if not getattr(settings, "IPCM_SWEEP", True):
        return
    now = time.monotonic()
    with _lock:
        if now - _last["at"] < getattr(settings, "IPCM_SWEEP_SECONDS", 300):
            return
        _last["at"] = now
    threading.Thread(target=_thread, name="ipcm-sweep", daemon=True).start()
