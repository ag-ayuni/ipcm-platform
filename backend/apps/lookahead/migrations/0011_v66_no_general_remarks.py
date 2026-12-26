"""6.6: the general Remarks and Action Date of the look-ahead are no longer used — each constraint has its own remarks and
action date. The values copied onto the activities are cleared (the imported files and their versions are unchanged)."""
from django.db import migrations


def clear(apps, schema_editor):
    apps.get_model("lookahead", "Activity").objects.exclude(remarks="", action_date=None).update(remarks="", action_date=None)


class Migration(migrations.Migration):

    dependencies = [
        ("lookahead", "0010_v621_critical_from_lookahead"),
    ]

    operations = [migrations.RunPython(clear, migrations.RunPython.noop)]
