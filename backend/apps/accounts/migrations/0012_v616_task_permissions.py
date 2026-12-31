"""6.16 — Task register: the PCM and Super Admin manage tasks; the Site Department updates the progress of its department's tasks."""
from django.db import migrations

ADD = {"PCM": ["manage_tasks"], "SUPER": ["manage_tasks"], "SITE": ["update_tasks"]}


def forward(apps, schema_editor):
    Role = apps.get_model("accounts", "Role")
    for code, perms in ADD.items():
        for r in Role.objects.filter(code=code):
            r.permissions = sorted(set(r.permissions or []) | set(perms))
            r.save(update_fields=["permissions"])


class Migration(migrations.Migration):
    dependencies = [("accounts", "0011_v615_department_config")]
    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]
