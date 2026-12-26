from django.conf import settings
from django.db import models

from apps.core.models import SCHEDULES, Project

# The constraints of Al-Ayuni's 4-week and 4-month look-ahead sheets, in file order (a tick = the constraint applies).
# key, column header as in the file, responsible party (the discipline the header names in brackets; otherwise the header itself).
CONSTRAINT_COLUMNS = [
    ("sub", "Subcontractor (Procurement)", "Procurement"),
    ("mat", "Material (Procurement)", "Procurement"),
    ("design", "Design & Information (Engineering)", "Engineering"),
    ("fin", "Financial", "Finance"),
    ("permits", "Permits & Regulatory (Interface)", "Interface"),
    ("site", "Site, Space & Access (PM)", "PM"),
    ("manpower", "Manpower (PM)", "PM"),
    ("plant", "Plant & Equipment (PM)", "PM"),
    ("hse", "HSE", "HSE"),
    ("quality", "Quality", "Quality"),
    ("commercial", "Contractual & Commercial", "Contractual & Commercial"),
]
CKEYS = [k for k, _, _ in CONSTRAINT_COLUMNS]
CLABEL = {k: l for k, l, _ in CONSTRAINT_COLUMNS}
COWNER = {k: o for k, _, o in CONSTRAINT_COLUMNS}
ACTIVITY_STATUSES = ["Not Started", "In Progress", "Completed"]

# key -> (label, lookup list key or None, type)
IMPORTED_FIELDS = {
    "budget": ("Budgeted Total Cost", None, "money"),
    "start": ("Start", None, "date"),
    "finish": ("Finish", None, "date"),
}
MANUAL_FIELDS = {
    "status": ("Readiness Status", "status", "list"),
    **{f"c_{k}": (l, None, "bool") for k, l, _ in CONSTRAINT_COLUMNS},
    **{f"d_{k}": (f"Action date — {l}", None, "date") for k, l, _ in CONSTRAINT_COLUMNS},
    **{f"r_{k}": (f"Remarks — {l}", None, "text") for k, l, _ in CONSTRAINT_COLUMNS},
    "action_by": ("Responsible party", "action_by", "list"),
}
HORIZONS = {"v4w": "4 weeks", "v4m": "4 months"}


class Activity(models.Model):
    class Approval(models.TextChoices):
        APPROVED = "approved", "Approved"
        DRAFT = "draft", "Draft"
        SUBMITTED = "submitted", "Awaiting PD"
        RETURNED = "returned", "Returned"

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="activities")
    schedule = models.CharField(max_length=3, choices=SCHEDULES, default="int", help_text="Internal (Al-Ayuni) or External (client) schedule")
    activity_id = models.CharField(max_length=60)
    name = models.CharField(max_length=300)
    # master schedule (imported, locked)
    budget = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    start = models.DateField(null=True, blank=True)
    finish = models.DateField(null=True, blank=True)
    start_actual = models.BooleanField(default=False, help_text="Start is an actual date (P6 “A” marker)")
    finish_actual = models.BooleanField(default=False, help_text="Finish is an actual date (P6 “A” marker) — activity complete")
    activity_status = models.CharField(max_length=20, blank=True, help_text="Not Started / In Progress / Completed (master schedule)")
    critical_value = models.IntegerField(null=True, blank=True, help_text="“Critical” column of the master schedule")
    wbs_major = models.CharField("Work category", max_length=120, blank=True, help_text="“Major Wbs” column")
    wbs_sub = models.CharField("Work package", max_length=120, blank=True, help_text="“Sub-Wbs” column")
    critical = models.BooleanField(default=False, help_text="Critical: “Critical” column ≤ the critical limit in System settings")
    in_master = models.BooleanField(default=True, help_text="Listed in the latest master schedule import")
    # baseline (copied from the master schedule version set as baseline)
    bl_budget = models.DecimalField(max_digits=16, decimal_places=2, null=True, blank=True)
    bl_start = models.DateField(null=True, blank=True)
    bl_finish = models.DateField(null=True, blank=True)
    bl_critical_value = models.IntegerField(null=True, blank=True)
    # current look-ahead windows: budgeted total cost of the activity when it is in the current 4-week / 4-month plan
    in_4w = models.BooleanField(default=False, help_text="Listed in the current 4-week look-ahead")
    in_4m = models.BooleanField(default=False, help_text="Listed in the current 4-month look-ahead")
    v4w = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    v4m = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    is_new = models.BooleanField(default=False)
    missing = models.BooleanField(default=False, help_text="Not in the latest master schedule")
    # readiness (approved values) — from the latest look-ahead version that lists the activity, or edited in the app
    status = models.CharField(max_length=20, blank=True)
    action_by = models.CharField(max_length=200, blank=True)
    action_date = models.DateField(null=True, blank=True)
    remarks = models.TextField(blank=True)
    readiness_version = models.ForeignKey("PlanVersion", null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
                                          help_text="Look-ahead version the readiness was last taken from")
    # approval cycle (PCM draft -> PD)
    approval = models.CharField(max_length=10, choices=Approval.choices, default=Approval.APPROVED)
    pending = models.JSONField(default=dict, blank=True, help_text="Proposed values {field: value}")
    return_note = models.TextField(blank=True)
    # No Issue confirmation (6.9): a No Issue readiness starts Not Confirmed; the PD or PCM confirms it.
    # Cleared whenever the readiness leaves No Issue, so a later No Issue starts Not Confirmed again.
    ni_confirmed = models.BooleanField("No Issue confirmed", default=False)
    ni_confirmed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    ni_confirmed_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["activity_id"]
        constraints = [models.UniqueConstraint(fields=["project", "schedule", "activity_id"], name="unique_activity_per_schedule")]
        indexes = [models.Index(fields=["project", "status"]), models.Index(fields=["project", "approval"]), models.Index(fields=["project", "critical"])]

    def __str__(self):
        return f"{self.activity_id} {self.name}"

    def save(self, *args, **kwargs):
        if self.status != "No Issue" and (self.ni_confirmed or self.ni_confirmed_by_id or self.ni_confirmed_at):
            self.ni_confirmed, self.ni_confirmed_by, self.ni_confirmed_at = False, None, None
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = {*kwargs["update_fields"], "ni_confirmed", "ni_confirmed_by", "ni_confirmed_at"}
        super().save(*args, **kwargs)

    @property
    def no_issue_confirmation(self):
        """Confirmed / Not Confirmed for a No Issue readiness; None otherwise."""
        if self.status != "No Issue":
            return None
        return "Confirmed" if self.ni_confirmed else "Not Confirmed"

    def effective(self, field):
        return self.pending.get(field, getattr(self, field)) if self.pending else getattr(self, field)

    def checked(self, preview=False):
        """Keys of the constraints ticked for this activity."""
        return [k for k in CKEYS if (self.effective(f"c_{k}") if preview else getattr(self, f"c_{k}"))]


for _k, _l, _o in CONSTRAINT_COLUMNS:
    Activity.add_to_class(f"c_{_k}", models.BooleanField(_l, default=False))
    Activity.add_to_class(f"d_{_k}", models.DateField(f"Action date — {_l}", null=True, blank=True))
    Activity.add_to_class(f"r_{_k}", models.TextField(f"Remarks — {_l}", blank=True, default=""))


class PlanVersion(models.Model):
    """One imported file: the master schedule, a weekly 4-week look-ahead or a monthly 4-month look-ahead.
    Each week / month keeps its own version; importing the same period again adds a revision and the latest revision is used."""
    KINDS = [("ms", "Master schedule"), ("4w", "4-week look-ahead"), ("4m", "4-month look-ahead")]
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="plan_versions")
    schedule = models.CharField(max_length=3, choices=SCHEDULES, default="int")
    kind = models.CharField(max_length=2, choices=KINDS)
    period = models.DateField(help_text="Week start (4W), first day of the month (4M) or data date (master)")
    revision = models.PositiveIntegerField(default=1)
    data_date = models.DateField(null=True, blank=True, help_text="Earliest start of the not-started activities in the file")
    file_name = models.CharField(max_length=255, blank=True)
    note = models.CharField(max_length=500, blank=True)
    is_baseline = models.BooleanField(default=False)
    superseded = models.BooleanField(default=False, help_text="A later revision of the same period exists")
    stats = models.JSONField(default=dict, blank=True)
    imported_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    imported_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-period", "-revision"]
        constraints = [models.UniqueConstraint(fields=["project", "schedule", "kind", "period", "revision"], name="one_revision_per_period")]

    RANK = {"ms": 0, "4m": 1, "4w": 2}

    @property
    def precedence(self):
        """Order in which look-ahead versions govern an activity's readiness: later data date first; on the same date the
        4-week plan (shorter, more detailed) over the 4-month plan; then the later import."""
        from apps.core.models import SystemSetting
        rule = SystemSetting.get().same_date_precedence
        rank = 0 if self.kind == "ms" or rule == "latest" else (2 if self.kind == rule else 1)
        return (self.data_date or self.period, rank, self.imported_at)


class PlanLine(models.Model):
    version = models.ForeignKey(PlanVersion, on_delete=models.CASCADE, related_name="lines")
    act = models.ForeignKey(Activity, null=True, blank=True, on_delete=models.SET_NULL, related_name="plan_lines")
    row = models.PositiveIntegerField(default=0)
    activity_id = models.CharField(max_length=60)
    name = models.CharField(max_length=300)
    budget = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    start = models.DateField(null=True, blank=True)
    finish = models.DateField(null=True, blank=True)
    start_actual = models.BooleanField(default=False)
    finish_actual = models.BooleanField(default=False)
    critical_value = models.IntegerField(null=True, blank=True)
    wbs_major = models.CharField(max_length=120, blank=True)
    wbs_sub = models.CharField(max_length=120, blank=True)
    activity_status = models.CharField(max_length=20, blank=True)
    status = models.CharField(max_length=20, blank=True)
    flags = models.JSONField(default=list, blank=True, help_text="Keys of the ticked constraints")
    columns = models.JSONField(default=dict, blank=True, help_text="Per constraint, as in the file: {key: {remarks, date}} (6.0 layout)")
    action_date = models.DateField(null=True, blank=True)
    remarks = models.TextField(blank=True)

    class Meta:
        ordering = ["row"]
        indexes = [models.Index(fields=["version", "activity_id"])]


class AcceptanceCase(models.Model):
    """Uncontrolled works for one responsible party: PD → VP PM → CEO Infra → Board, with a cost-reduction loop."""
    STEPS = [("vp", "VP of Project Management"), ("ceo", "CEO — Infrastructure BU"), ("board", "Board"), ("cr", "Cost reduction"), ("done", "Accepted")]
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="cases")
    schedule = models.CharField(max_length=3, choices=SCHEDULES, default="int")
    number = models.CharField(max_length=30)
    party = models.CharField(max_length=200)
    horizon = models.CharField(max_length=4, choices=[(k, v) for k, v in HORIZONS.items()])
    value = models.DecimalField(max_digits=16, decimal_places=2)
    earliest_due = models.DateField(null=True, blank=True)
    risk = models.CharField(max_length=10, default="Low")
    step = models.CharField(max_length=6, choices=STEPS, default="vp")
    cr_from = models.CharField(max_length=6, blank=True)
    activities = models.ManyToManyField(Activity, related_name="cases")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    step_since = models.DateTimeField(auto_now_add=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def savings(self):
        return sum((e.saving or 0) for e in self.events.all())

    @property
    def value_to_accept(self):
        return self.value - self.savings


class CaseEvent(models.Model):
    case = models.ForeignKey(AcceptanceCase, on_delete=models.CASCADE, related_name="events")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    role = models.CharField(max_length=8)
    step = models.CharField(max_length=6, blank=True)
    action = models.CharField(max_length=20)  # submitted | accepted | cost_reduction | plan | confirmed
    note = models.TextField(blank=True)
    target = models.DecimalField(max_digits=16, decimal_places=2, null=True, blank=True)
    saving = models.DecimalField(max_digits=16, decimal_places=2, null=True, blank=True)
    risk = models.CharField(max_length=10, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
