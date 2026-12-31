from django.core.management.base import BaseCommand

from apps.core import sweep


class Command(BaseCommand):
    help = "Run the scheduled sweep now: automatic No Issue confirmations, look-ahead confirmation overdue notices, constraint reminders and overdue escalations."

    def handle(self, *args, **opts):
        res = sweep.run(force=True)
        self.stdout.write(str(res))
