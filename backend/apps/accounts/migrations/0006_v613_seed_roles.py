"""Seed the built-in roles (permissions as in apps.accounts.roles.BUILTIN) and carry over the e-mail role switches of 6.12."""
from django.db import migrations


def seed(apps, schema_editor):
    from apps.accounts.roles import BUILTIN
    Role = apps.get_model("accounts", "Role")
    EmailSetting = apps.get_model("core", "EmailSetting")
    es = EmailSetting.objects.filter(pk=1).first()
    picked = set(es.roles or []) if es and es.roles else None        # 6.12: empty = every role
    for i, (code, name, scope, desc, perms) in enumerate(BUILTIN):
        Role.objects.update_or_create(code=code, defaults=dict(name=name, scope=scope, description=desc[:300], permissions=list(perms),
                                                               is_system=True, is_active=True, sort=(i + 1) * 10,
                                                               email_notify=True if picked is None else code in picked))


class Migration(migrations.Migration):
    dependencies = [("accounts", "0005_v613_roles"), ("core", "0024_v612_email_settings")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
