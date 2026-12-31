"""6.14.1 — e-mail switches follow the Roles & Responsibilities matrix: every role that receives notifications in the matrix is
switched on (they take effect once System settings → E-mail notifications is on); the Planner (no notifications) is off.
Per-person switches (Always / Never) are kept."""
from django.db import migrations

ON = ("SUPER", "PCM", "PD", "PM", "SITE", "FOCAL", "HOD", "VP", "CEO", "BOARD")


def forward(apps, schema_editor):
    Role = apps.get_model("accounts", "Role")
    Role.objects.filter(code__in=ON).update(email_notify=True)
    Role.objects.filter(code="PLAN").update(email_notify=False)


class Migration(migrations.Migration):
    dependencies = [("accounts", "0008_v614_roles_matrix")]
    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]
