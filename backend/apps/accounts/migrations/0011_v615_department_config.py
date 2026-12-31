"""6.15 — configurable departments: role department scopes (Site Department → member; Focal Point, Head of Department →
head office; custom roles with the department permissions follow them) and the earlier department names kept as aliases."""
from django.db import migrations

ALIASES = {"Technical": ["Engineering"], "Project Management": ["PM", "Project Management (PM)"], "Commercial": ["Contractual & Commercial", "Contractual and Commercial"],
           "Construction Management": ["Construction"]}


def forward(apps, schema_editor):
    Role = apps.get_model("accounts", "Role")
    for r in Role.objects.all():
        perms = set(r.permissions or [])
        if r.code == "SITE" or (r.scope == "project" and "request_closure" in perms):
            r.department_scope = "member"
        elif r.code in ("FOCAL", "HOD") or (r.scope == "global" and "follow_up_department" in perms):
            r.department_scope = "head_office"
        r.save(update_fields=["department_scope"])
    LV = apps.get_model("core", "LookupValue")
    for v in LV.objects.filter(list__key="action_by", value__in=list(ALIASES)):
        v.aliases = sorted(set(v.aliases or []) | set(ALIASES[v.value]))
        v.save(update_fields=["aliases"])


class Migration(migrations.Migration):
    dependencies = [("accounts", "0010_role_department_scope_alter_role_is_system"), ("accounts", "0009_v6141_email_switches"),
                    ("core", "0029_lookupvalue_aliases_systemsetting_la_confirm_hours_and_more")]
    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]
