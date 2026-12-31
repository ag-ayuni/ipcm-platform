"""6.17 — Task register: tasks are created by the constraint's responsible department (Site Department), no longer by the PCM;
the PCM confirms the closure requests that completed tasks send."""
from django.db import migrations

ADD = {"SITE": ["manage_tasks"]}
REMOVE = {"PCM": ["manage_tasks"], "SUPER": ["manage_tasks"]}


def forward(apps, schema_editor):
    Role = apps.get_model("accounts", "Role")
    for code, perms in ADD.items():
        for r in Role.objects.filter(code=code):
            r.permissions = sorted(set(r.permissions or []) | set(perms))
            r.save(update_fields=["permissions"])
    for code, perms in REMOVE.items():
        for r in Role.objects.filter(code=code):
            r.permissions = sorted(set(r.permissions or []) - set(perms))
            r.save(update_fields=["permissions"])


class Migration(migrations.Migration):
    dependencies = [("accounts", "0012_v616_task_permissions")]
    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]
