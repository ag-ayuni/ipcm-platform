"""6.0: the engineering and procurement modules are removed. Their constraints, lookup lists, import history and stored
import rules are deleted, and their database tables dropped. The audit trail keeps its entries (it is append-only)."""
from django.db import migrations, models

LOG_LISTS = ("e_stage", "e_system", "e_sub", "codes", "p_cat", "p_item", "p_lead", "p_unit", "p_just", "hold")
TABLE_PREFIXES = ("engineering_", "procurement_")
LINK_TABLES = ("controls_constraint_deliverables", "controls_constraint_items")


def retire(apps, schema_editor):
    C = apps.get_model("controls", "Constraint")
    C.objects.filter(source__in=("engineering", "procurement")).delete()          # their events go with them
    apps.get_model("core", "LookupList").objects.filter(key__in=LOG_LISTS).delete()
    apps.get_model("core", "ImportBatch").objects.filter(kind__in=("eng", "proc")).delete()
    S = apps.get_model("core", "SystemSetting")
    for s in S.objects.all():
        rules = dict(s.import_rules or {})
        if rules.pop("eng", None) is not None or rules.pop("proc", None) is not None:
            s.import_rules = rules
            s.save(update_fields=["import_rules"])
    conn = schema_editor.connection
    with conn.cursor() as cur:
        tables = conn.introspection.table_names(cur)
        for t in [*LINK_TABLES, *[t for t in tables if t.startswith(TABLE_PREFIXES)]]:
            if t in tables:
                schema_editor.execute(f'DROP TABLE IF EXISTS "{t}" CASCADE' if conn.vendor == "postgresql" else f'DROP TABLE IF EXISTS "{t}"')
        if "django_migrations" in tables:
            cur.execute("DELETE FROM django_migrations WHERE app IN ('engineering', 'procurement')")
    CT = apps.get_model("contenttypes", "ContentType")
    CT.objects.filter(app_label__in=("engineering", "procurement")).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("controls", "0008_open_closed_only"),
        ("core", "0019_v60_retire_logs"),
        ("contenttypes", "0002_remove_content_type_name"),
    ]
    operations = [
        migrations.RunPython(retire, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="constraint", name="source",
            field=models.CharField(choices=[("register", "Look-ahead register"), ("manual", "Raised manually")], default="manual", max_length=12),
        ),
    ]
