"""v3.1: a constraint must hold look-ahead work. Constraints registered automatically from the engineering log without linked
activities, and all automatic procurement-log constraints (the log has no activity reference), are cancelled with a note."""
from django.db import migrations

NOTE = ("Retired in v3.1: registered automatically from the log without any look-ahead activity. A constraint must hold look-ahead "
        "work — raise it again from the drawing or material and link the activities, or fill “P6 Referance” in the engineering log.")


def retire(apps, schema):
    C = apps.get_model("controls", "Constraint")
    E = apps.get_model("controls", "ConstraintEvent")
    qs = C.objects.filter(source__in=("engineering", "procurement"), status__in=("open", "in_progress", "resolved"))
    for c in qs:
        if c.source == "procurement" or not c.activities.exists():
            c.status = "cancelled"
            c.save(update_fields=["status"])
            E.objects.create(constraint=c, action="Cancelled", note=NOTE)


class Migration(migrations.Migration):
    dependencies = [("controls", "0002_remove_weekly_plans")]
    operations = [migrations.RunPython(retire, migrations.RunPython.noop)]
