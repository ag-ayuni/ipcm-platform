from django.db import migrations

OLD, NEW = "No constraint column ticked", "No constraint selected"


def forward(apps, schema_editor):
    C = apps.get_model("controls", "Constraint")
    C.objects.filter(category=OLD).update(category=NEW)
    for c in C.objects.filter(title__endswith="— no constraint column ticked"):
        c.title = c.title.replace("— no constraint column ticked", "— no constraint selected")
        c.save(update_fields=["title"])


class Migration(migrations.Migration):
    dependencies = [("controls", "0005_v34_register")]
    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]
