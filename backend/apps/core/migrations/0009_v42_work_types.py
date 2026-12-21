from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0008_v41")]
    operations = [
        migrations.AddField(model_name="systemsetting", name="work_types",
                            field=models.JSONField(blank=True, default=list,
                                                   help_text="Activity ID prefix → work type, used for the critical path split")),
    ]
