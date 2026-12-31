"""6.14 — Roles & Responsibilities matrix.

* Built-in roles re-seeded from apps.accounts.roles.BUILTIN (Super Admin, PCM, PD, PM, Site Department, Head Office Focal Point,
  Head of Department, Planner; VP, CEO, Board and System administrator unchanged).
* Holders of the retired roles move: Engineering coordinator → Site Department (Technical), Procurement officer → Site Department
  (Procurement), Site / Construction engineer → Site Department, Project viewer → Planner. Global HQ viewers and auditors become
  Planner on every active project (read-only, as before). The retired built-in roles are removed.
* Responsible departments renamed: Engineering → Technical, PM → Project Management, Contractual & Commercial → Commercial.
* No Issue activities confirmed in 6.9–6.13 keep their confirmation (classification Confirmed).
"""
from django.db import migrations

RENAME = {"Engineering": "Technical", "PM": "Project Management", "Contractual & Commercial": "Commercial"}


def forward(apps, schema_editor):
    from apps.accounts.roles import BUILTIN, DEPARTMENTS, RETIRED
    Role = apps.get_model("accounts", "Role")
    User = apps.get_model("accounts", "User")
    PM = apps.get_model("accounts", "ProjectMembership")
    Project = apps.get_model("core", "Project")
    keep_notify = {r.code: r.email_notify for r in Role.objects.all()}
    for i, (code, name, scope, desc, perms) in enumerate(BUILTIN):
        Role.objects.update_or_create(code=code, defaults=dict(name=name, scope=scope, description=desc[:300], permissions=list(perms),
                                                               is_system=True, is_active=True, sort=(i + 1) * 10,
                                                               email_notify=keep_notify.get(code, True)))
    for old, (new, dept) in RETIRED.items():
        for m in PM.objects.filter(role=old):
            m.role = new
            if dept and not m.department:
                m.department = dept
            m.save()
        projects = list(Project.objects.filter(is_active=True))
        for u in User.objects.filter(global_role=old):
            for p in projects:
                PM.objects.get_or_create(user=u, project=p, defaults={"role": new})
            u.global_role = ""
            u.save()
        Role.objects.filter(code=old, is_system=True).delete()
    # departments
    LV = apps.get_model("core", "LookupValue")
    LL = apps.get_model("core", "LookupList")
    lst = LL.objects.filter(key="action_by").first()
    if lst:
        lst.label = "Responsible department"
        lst.save()
        for old, new in RENAME.items():
            v = LV.objects.filter(list=lst, value=old).first()
            if v:
                if LV.objects.filter(list=lst, value=new).exists():
                    v.delete()
                else:
                    v.value = new
                    v.save()
        have = set(LV.objects.filter(list=lst).values_list("value", flat=True))
        n = LV.objects.filter(list=lst).count()
        for d in DEPARTMENTS:
            if d not in have:
                LV.objects.create(list=lst, value=d, sort_order=n)
                n += 1
    Activity = apps.get_model("lookahead", "Activity")
    Constraint = apps.get_model("controls", "Constraint")
    for old, new in RENAME.items():
        Activity.objects.filter(action_by=old).update(action_by=new)
        Constraint.objects.filter(owner_party=old).update(owner_party=new)
        PM.objects.filter(department=old).update(department=new)
    Activity.objects.filter(status="No Issue", ni_confirmed=True).update(ni_state="confirmed")
    for c in Constraint.objects.filter(assigned_at__isnull=True).only("id", "created_at"):
        Constraint.objects.filter(pk=c.pk).update(assigned_at=c.created_at)


class Migration(migrations.Migration):
    dependencies = [("accounts", "0007_projectmembership_department_user_department"), ("core", "0027_sweepstate_notification_cc_noticelog"),
                    ("lookahead", "0014_activity_ni_auto_activity_ni_due_activity_ni_note_and_more"),
                    ("controls", "0012_constraint_assigned_at_constraintrequest")]
    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]
