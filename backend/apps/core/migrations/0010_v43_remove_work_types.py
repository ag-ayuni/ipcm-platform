from django.db import migrations


class Migration(migrations.Migration):
    """Work type now comes from the Work Category (Major WBS) and Work Package (Sub-WBS) columns of the files."""
    dependencies = [("core", "0009_v42_work_types")]
    operations = [migrations.RemoveField(model_name="systemsetting", name="work_types")]
