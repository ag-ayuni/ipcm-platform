"""6.1: a look-ahead constraint is one constraint column with one remark, holding one line per activity.
The previous one-constraint-per-activity records are rebuilt by the next synchronisation (manage.py sync_constraints,
run at start-up); constraints raised by hand keep their history and get one line per linked activity."""
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def rebuild(apps, schema_editor):
    C = apps.get_model("controls", "Constraint")
    L = apps.get_model("controls", "ConstraintLine")
    C.objects.filter(source="register").delete()
    for c in C.objects.filter(source="manual").prefetch_related("activities"):
        closed = c.status == "closed"
        L.objects.bulk_create([L(constraint=c, activity=a, status=c.status, identified=c.date_identified, action_date=c.required_by,
                                 date_source="manual", closed_on=c.actual_date if closed else None, closed_how="constraint" if closed else "",
                                 closed_by_id=c.verified_by_id if closed else None, evidence=c.evidence if closed else "") for a in c.activities.all()],
                              ignore_conflicts=True)


class Migration(migrations.Migration):
    dependencies = [
        ("controls", "0009_v60_retire_log_modules"),
        ("lookahead", "0009_v60_column_remarks"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.AddField(model_name="constraint", name="column", field=models.CharField(blank=True, help_text="Constraint column key of the look-ahead (blank: none ticked, or raised by hand)", max_length=20)),
        migrations.AlterField(model_name="constraint", name="source_key", field=models.CharField(blank=True, help_text="col|<schedule>|<column key>|<remarks> for look-ahead constraints", max_length=500)),
        migrations.CreateModel(
            name="ConstraintLine",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("status", models.CharField(choices=[("open", "Open"), ("closed", "Closed")], default="open", max_length=8)),
                ("action_date", models.DateField(blank=True, help_text="Action date of the constraint column for this activity (or the activity's Action Date)", null=True)),
                ("date_source", models.CharField(blank=True, help_text="column = the column's own action date · file = the activity's Action Date · calculated", max_length=10)),
                ("identified", models.DateField()),
                ("closed_on", models.DateField(blank=True, null=True)),
                ("closed_how", models.CharField(blank=True, choices=[("source", "Cleared in the look-ahead"), ("person", "Closed by a person"), ("constraint", "Closed with the constraint")], max_length=10)),
                ("evidence", models.TextField(blank=True)),
                ("released_v4w", models.DecimalField(decimal_places=2, default=0, max_digits=16)),
                ("released_v4m", models.DecimalField(decimal_places=2, default=0, max_digits=16)),
                ("activity", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="constraint_lines", to="lookahead.activity")),
                ("closed_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="+", to=settings.AUTH_USER_MODEL)),
                ("constraint", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="lines", to="controls.constraint")),
            ],
            options={"ordering": ["action_date", "id"],
                     "indexes": [models.Index(fields=["constraint", "status"], name="controls_co_constra_095fbf_idx"), models.Index(fields=["activity", "status"], name="controls_co_activit_5d40c7_idx")],
                     "constraints": [models.UniqueConstraint(fields=("constraint", "activity"), name="one_line_per_constraint_activity")]},
        ),
        migrations.RunPython(rebuild, migrations.RunPython.noop),
    ]
