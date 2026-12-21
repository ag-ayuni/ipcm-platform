"""Shared lookup lists: definitions, defaults, usage counts and rename/merge across every project."""
from django.apps import apps
from django.db import transaction
from django.db.models import Count

from .models import LookupList, LookupValue

# key, label, group, used in, locked, classified, usage [(app.Model, field)]
DEFINITIONS = [
    ("status", "Readiness Status", "la", "4-week / 4-month look-ahead → Readiness Status (drives every summary)", True, False, [("lookahead.Activity", "status")]),
    ("action_by", "Responsible party", "la", "Activity → Responsible party · Constraint register → Responsible party; one acceptance case per party", False, False,
     [("lookahead.Activity", "action_by"), ("controls.Constraint", "owner_party")]),
    ("c_category", "Constraint category", "ctl", "Constraint register → Category", False, False, [("controls.Constraint", "category")]),
    ("bu", "Business units", "gen", "Projects and users → Business unit", False, False, [("core.Project", "business_unit"), ("accounts.User", "business_unit")]),
]
USAGE = {d[0]: d[6] for d in DEFINITIONS}
DEFAULTS = {
    "status": [("No Issue", "Ready to proceed in its window", ""), ("Controlled", "A constraint the project team can remove itself", ""),
               ("Uncontrolled", "Held by a party outside the site team — needs VP, CEO and Board acceptance", "")],
    "c_category": [(c, d, "") for c, d in (
        ("Engineering", "IFC / shop drawings, design approvals"), ("Procurement", "Material delivery, POs, submittals"), ("Manpower", "Crews and labour"),
        ("Equipment", "Plant and machinery"), ("Access", "Work front, detours, site access"), ("Permits", "Authority permits, inspections"),
        ("Quality", "Inspections, tests, NCRs"), ("HSE", "Health, safety and environment"), ("Finance", "Budget approval, payments"),
        ("Client Approval", "Client / consultant approvals (e.g. RCRC)"), ("Subcontractor", "Subcontractor mobilisation and performance"),
        ("Interface / Utilities", "Utility owners and other contractors"), ("Predecessor", "Previous activity not complete"), ("Other", ""))],
    "bu": [("Infrastructure BU", "", ""), ("HQ", "", ""), ("Equipment BU", "", ""), ("Production BU", "", "")],
    # the parties named by the look-ahead constraints
    "action_by": [("Procurement", "Subcontractor and material columns", ""), ("Engineering", "Design & Information column", ""),
                  ("Interface", "Permits & Regulatory column", ""), ("PM", "Site, Space & Access · Manpower · Plant & Equipment columns", ""),
                  ("HSE", "", ""), ("Quality", "", ""), ("Contractual & Commercial", "", "")],
}


def ensure_definitions():
    LookupList.objects.exclude(key__in=[d[0] for d in DEFINITIONS]).delete()   # lists of columns the files no longer have
    for i, (key, label, group, used, locked, classified, _) in enumerate(DEFINITIONS):
        lst, _ = LookupList.objects.update_or_create(key=key, defaults=dict(label=label, group=group, used_in=used, locked=locked, classified=classified, sort=i))
        for j, (v, d, c) in enumerate(DEFAULTS.get(key, [])):
            LookupValue.objects.get_or_create(list=lst, value=v, defaults=dict(description=d, classification=c, sort_order=j))


def usage(key):
    counts = {}
    for model_label, field in USAGE.get(key, []):
        M = apps.get_model(model_label)
        for row in M.objects.exclude(**{field: ""}).values(field).order_by().annotate(n=Count("id")):
            counts[row[field]] = counts.get(row[field], 0) + row["n"]
    return counts


def rename(value_obj, new_value):
    """Rename a value everywhere; if the new value already exists, merge into it."""
    key, old = value_obj.list.key, value_obj.value
    new_value = new_value.strip()
    n = 0
    with transaction.atomic():
        for model_label, field in USAGE.get(key, []):
            M = apps.get_model(model_label)
            n += M.objects.filter(**{field: old}).update(**{field: new_value})
        if key in {d[0] for d in DEFINITIONS if d[2] == "la"}:
            Activity = apps.get_model("lookahead.Activity")
            for a in Activity.objects.filter(**{f"pending__{key}": old}):
                a.pending[key] = new_value
                a.save(update_fields=["pending"])
                n += 1
        target = LookupValue.objects.filter(list=value_obj.list, value=new_value).exclude(pk=value_obj.pk).first()
        if target:
            value_obj.delete()
            merged = True
        else:
            value_obj.value = new_value
            value_obj.save()
            merged = False
    return n, merged
