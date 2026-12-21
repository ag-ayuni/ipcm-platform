from django.db import migrations
from django.utils import timezone


def retire_grouped(apps, schema_editor):
    """Until v3.3 look-ahead constraints were grouped (Status + Constraint + Action By + Conclusion) and engineering
    constraints by system and discipline. From v3.4 there is one constraint per activity / drawing / item, so the open
    grouped ones are cancelled with a note; their history stays."""
    C = apps.get_model("controls", "Constraint")
    E = apps.get_model("controls", "ConstraintEvent")
    now = timezone.now()
    for c in C.objects.filter(source__in=("register", "engineering"), status__in=("open", "in_progress", "resolved")):
        k = c.source_key or ""
        if (c.source == "register" and k.startswith("la|")) or (c.source == "engineering" and k.count("|") == 2):
            c.status, c.status_since = "cancelled", now
            c.save(update_fields=["status", "status_since"])
            E.objects.create(constraint=c, action="Cancelled",
                             note="Replaced in v3.4 by one constraint per activity (look-ahead) or per delayed drawing (engineering log).")


class Migration(migrations.Migration):
    dependencies = [("controls", "0004_remove_constraint_v3m_constraint_categories_and_more")]
    operations = [migrations.RunPython(retire_grouped, migrations.RunPython.noop)]
