"""6.2.1: activities that the master schedule does not list are critical when their look-ahead “Critical” (total float)
is at or below the critical limit (they were never flagged before)."""
from django.db import migrations


def reflag(apps, schema_editor):
    S = apps.get_model("core", "SystemSetting")
    A = apps.get_model("lookahead", "Activity")
    s = S.objects.first()
    limit = s.critical_limit if s else 2
    A.objects.filter(in_master=False, critical_value__lte=limit).update(critical=True)
    A.objects.filter(in_master=False).exclude(critical_value__lte=limit).update(critical=False)


class Migration(migrations.Migration):
    dependencies = [("lookahead", "0009_v60_column_remarks"), ("core", "0019_v60_retire_logs")]
    operations = [migrations.RunPython(reflag, migrations.RunPython.noop)]
