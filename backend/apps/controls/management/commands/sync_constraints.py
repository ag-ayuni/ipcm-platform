"""Synchronise the look-ahead constraints of every project (one constraint per look-ahead constraint and schedule, one line
per activity with that constraint's own remarks and action date). Idempotent; run at start-up so an upgrade rebuilds the constraints from the current look-ahead.

Upgrade from 6.1–6.6 (constraints grouped by remarks): the look-ahead constraints are rebuilt one per constraint, and every activity closed by a person or with its constraint is closed again in its new constraint —
same date, person, evidence and released amount."""
from django.core.management.base import BaseCommand
from apps.controls import services as cs
from apps.core.models import Project


class Command(BaseCommand):
    help = "Synchronise the look-ahead constraints of every project"

    def add_arguments(self, parser):
        parser.add_argument("--if-needed", action="store_true",
                            help="Only projects that need it: no look-ahead constraints yet, or constraints of an earlier version")

    def handle(self, *args, **opts):
        try:
            return self._handle(*args, **opts)
        finally:
            from apps.core.perf import bump     # data may have changed: cached read answers must be recomputed
            bump()

    def _handle(self, *args, **opts):
        from apps.controls.models import ConstraintLine
        for p in Project.objects.all():
            reg = p.constraints.filter(source="register")
            old = any(cs.is_old_key(k) for k in reg.values_list("source_key", flat=True))
            if old:
                r, moved = cs.rebuild_keys(p)
                self.stdout.write(f"{p.code}: rebuilt one constraint per look-ahead constraint — {r.get('constraints', 0)} constraints over {r.get('activities', 0)} activities; "
                                  f"{moved} closed activities carried over")
                continue
            if opts["if_needed"] and (not p.activities.filter(status__in=("Controlled", "Uncontrolled")).exists()
                                      or ConstraintLine.objects.filter(constraint__in=reg).exists()):
                continue
            r = cs.sync_register(p)
            if r:
                self.stdout.write(f"{p.code}: {r.get('constraints', 0)} constraints over {r.get('activities', 0)} activities")
