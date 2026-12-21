"""6.6: the look-ahead check that stops the import now reads each constraint's own “Remarks for …” and “Action date for …”
(the general Remarks and Action Date columns are no longer used). It starts off, since the meaning changed; an
administrator switches it on in Import & data rules → Checks."""
from django.db import migrations, models


def switch_off(apps, schema_editor):
    apps.get_model("core", "SystemSetting").objects.update(la_require_remarks_action_date=False)


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0019_v60_retire_logs"),
    ]

    operations = [
        migrations.AlterField(
            model_name="systemsetting",
            name="la_require_remarks_action_date",
            field=models.BooleanField(default=False, help_text="Look-ahead imports stop when a constraint ticked on a Controlled or Uncontrolled activity has no remarks or no action date of its own"),
        ),
        migrations.RunPython(switch_off, migrations.RunPython.noop),
    ]
