"""Project controls: constraints and the activities they hold.

A constraint is one constraint of the look-ahead (e.g. Subcontractor (Procurement)) per schedule; it holds every activity
that has that constraint ticked — one ConstraintLine per activity, with that constraint's own remarks and action date. The general Remarks / Action Date columns of the file are not used.
A line is closed on its own (its amount is released) or with the whole constraint; the constraint closes when its last
open line closes. Lifecycle: Identify → Register → Assign → Close (status Open or Closed).
"""
from django.conf import settings
from django.db import models

from apps.core.models import Project

CATEGORIES = ["Engineering", "Procurement", "Manpower", "Equipment", "Access", "Permits", "Quality", "HSE", "Finance",
              "Client Approval", "Subcontractor", "Interface / Utilities", "Predecessor", "Other"]
OPEN_STATES = ("open",)


class Constraint(models.Model):
    # Two states only: Open (default) → Closed. A constraint cannot be cancelled; a closed one can be reopened.
    STATUS = [("open", "Open"), ("closed", "Closed")]
    PRIORITY = [("Low", "Low"), ("Medium", "Medium"), ("High", "High"), ("Critical", "Critical")]
    SOURCES = [("register", "Look-ahead register"), ("manual", "Raised manually")]
    ESCALATION = [(0, "Project team"), (1, "Project Director"), (2, "VP of Project Management"), (3, "CEO — Infrastructure BU")]

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="constraints")
    schedule = models.CharField(max_length=3, blank=True, help_text="int / ext for look-ahead constraints; blank for the logs and manual ones")
    number = models.CharField(max_length=20)
    title = models.CharField(max_length=300)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=60, blank=True)
    categories = models.JSONField(default=list, blank=True, help_text="Readiness items from the file: [{area: S/C|Material|Engineering|Finance|Interface, item}]")
    control = models.CharField(max_length=20, blank=True, help_text="Controlled (site team removes it) or Uncontrolled (outside party)")
    source = models.CharField(max_length=12, choices=SOURCES, default="manual")
    source_key = models.CharField(max_length=500, blank=True, help_text="col|<schedule>|<column key>|<remarks> for look-ahead constraints")
    column = models.CharField(max_length=20, blank=True, help_text="Constraint key of the look-ahead (blank: none ticked, or raised by hand)")
    # ownership
    owner_party = models.CharField("Responsible department / party", max_length=200, blank=True)
    assigned_at = models.DateTimeField(null=True, blank=True, help_text="When the responsible department received it (starts the three days for Not Our Responsibility)")
    owner_user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="owned_constraints")
    conclusion = models.CharField("Conclusion", max_length=200, blank=True)
    package = models.CharField("WBS / package", max_length=200, blank=True)
    # dates
    date_identified = models.DateField()
    need_date = models.DateField(null=True, blank=True, help_text="Earliest planned start of the work it holds")
    required_by = models.DateField(null=True, blank=True, help_text="Required clearance date — before the planned start")
    required_manual = models.BooleanField(default=False, help_text="Required date set by a person; synchronisation leaves it alone")
    required_source = models.CharField(max_length=10, blank=True, help_text="file = action date / planned date in the file · calculated = start − clearance buffer · manual")
    forecast_date = models.DateField(null=True, blank=True)
    actual_date = models.DateField(null=True, blank=True)
    # state
    status = models.CharField(max_length=12, choices=STATUS, default="open")
    status_since = models.DateTimeField(auto_now_add=True)
    priority = models.CharField(max_length=10, choices=PRIORITY, default="Medium")
    critical = models.BooleanField(default=False, help_text="Threatens critical-path activities or milestones")
    escalation = models.PositiveSmallIntegerField(choices=ESCALATION, default=0)
    impact = models.TextField(blank=True)
    evidence = models.TextField(blank=True, help_text="Evidence of resolution (reference, document, inspection)")
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    verified_at = models.DateTimeField(null=True, blank=True)
    # exposure: approved values of the linked activities
    v4w = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    v4m = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    # every activity ever held (open and closed lines); the state of each is in ConstraintLine
    activities = models.ManyToManyField("lookahead.Activity", blank=True, related_name="constraints")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if self.owner_party:
            from apps.core.departments import normalize
            self.owner_party = normalize(self.owner_party)
        super().save(*args, **kwargs)

    class Meta:
        ordering = ["required_by", "number"]
        constraints = [models.UniqueConstraint(fields=["project", "number"], name="unique_constraint_number")]
        indexes = [models.Index(fields=["project", "status"]), models.Index(fields=["project", "source_key"])]

    def __str__(self):
        return f"{self.number} {self.title}"

    @property
    def is_open(self):
        return self.status in OPEN_STATES


class ConstraintEvent(models.Model):
    constraint = models.ForeignKey(Constraint, on_delete=models.CASCADE, related_name="events")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    role = models.CharField(max_length=8, blank=True)
    action = models.CharField(max_length=60)
    note = models.TextField(blank=True)
    changes = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]


class ConstraintRequest(models.Model):
    """A department's request on one of its constraints, decided by the PCM (6.14).

    * closure — the department says it is cleared. The PCM classifies it as No Issue (closed, work released), reclassifies it as
      Uncontrollable (stays open), or reclassifies it as Controllable and transfers it to another department.
    * not_ours — Not Our Responsibility, within three days of receiving it, with a justification. The PCM reassigns it to another
      department or rejects the request."""
    KINDS = [("closure", "Closure request"), ("not_ours", "Not Our Responsibility"), ("tasks", "Closure request — tasks completed")]
    STATUS = [("pending", "Awaiting the PCM"), ("decided", "Decided"), ("withdrawn", "Withdrawn by the department")]
    DECISIONS = [("no_issue", "No Issue — closed"), ("uncontrolled", "Reclassified as Uncontrollable"), ("controlled", "Reclassified as Controllable and transferred"),
                 ("reassigned", "Reassigned to another department"), ("rejected", "Rejected — stays with the department"),
                 ("confirmed", "Closure confirmed — closed"), ("returned", "Returned — the work is not complete")]
    constraint = models.ForeignKey(Constraint, on_delete=models.CASCADE, related_name="requests")
    task = models.ForeignKey("ConstraintTask", null=True, blank=True, on_delete=models.SET_NULL, related_name="closure_requests",
                             help_text="tasks — the task whose completion sent the request (6.17)")
    kind = models.CharField(max_length=10, choices=KINDS)
    status = models.CharField(max_length=10, choices=STATUS, default="pending")
    department = models.CharField(max_length=200, blank=True, help_text="The department that submitted it")
    note = models.TextField(help_text="Evidence of clearance (closure) or justification (Not Our Responsibility)")
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    requested_at = models.DateTimeField(auto_now_add=True)
    decision = models.CharField(max_length=12, choices=DECISIONS, blank=True)
    decision_note = models.TextField(blank=True)
    to_department = models.CharField(max_length=200, blank=True)
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-requested_at", "-id"]
        indexes = [models.Index(fields=["status", "kind"])]


class ConstraintLine(models.Model):
    """One activity held by a constraint. Closing a line releases the activity's amount for that constraint."""
    STATUS = [("open", "Open"), ("closed", "Closed")]
    CLOSED_BY = [("source", "Cleared in the look-ahead"), ("person", "Closed by a person"), ("constraint", "Closed with the constraint")]

    constraint = models.ForeignKey(Constraint, on_delete=models.CASCADE, related_name="lines")
    activity = models.ForeignKey("lookahead.Activity", on_delete=models.CASCADE, related_name="constraint_lines")
    status = models.CharField(max_length=8, choices=STATUS, default="open")
    action_date = models.DateField(null=True, blank=True, help_text="The constraint's own action date for this activity (“Action date for …”)")
    date_source = models.CharField(max_length=10, blank=True, help_text="column = the constraint's own action date · manual = raised by hand · blank = none in the file")
    identified = models.DateField()
    closed_on = models.DateField(null=True, blank=True)
    closed_how = models.CharField(max_length=10, choices=CLOSED_BY, blank=True)
    closed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    evidence = models.TextField(blank=True)
    # amount released when the line closed (the activity's approved values at that moment)
    released_v4w = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    released_v4m = models.DecimalField(max_digits=16, decimal_places=2, default=0)

    class Meta:
        ordering = ["action_date", "id"]
        constraints = [models.UniqueConstraint(fields=["constraint", "activity"], name="one_line_per_constraint_activity")]
        indexes = [models.Index(fields=["constraint", "status"]), models.Index(fields=["activity", "status"])]

    @property
    def is_open(self):
        return self.status == "open"


class ConstraintTask(models.Model):
    """Clearance Task Register task (6.16, 6.17): the work that clears a constraint, created by the constraint's responsible department and
    assigned to one of its people, with dates (the end on or before the constraint's action date), progress and subtasks.
    When the constraint's last open task is completed (100 %), a closure request goes to the PCM, who confirms the closure
    (the constraint closes on the completion date) or returns it to the department."""
    STATUS = [("open", "Not started"), ("in_progress", "In progress"), ("completed", "Completed"), ("cancelled", "Cancelled")]
    PRIORITY = [("Low", "Low"), ("Medium", "Medium"), ("High", "High"), ("Critical", "Critical")]
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="constraint_tasks")
    constraint = models.ForeignKey(Constraint, on_delete=models.CASCADE, related_name="tasks")
    number = models.CharField(max_length=20)
    title = models.CharField(max_length=300)
    description = models.TextField(blank=True)
    department = models.CharField("Responsible department", max_length=200, blank=True)
    assignee = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="constraint_tasks")
    priority = models.CharField(max_length=10, choices=PRIORITY, default="Medium")
    start_date = models.DateField(null=True, blank=True)
    due_date = models.DateField(null=True, blank=True)
    progress = models.PositiveSmallIntegerField(default=0)
    status = models.CharField(max_length=12, choices=STATUS, default="open")
    completed_date = models.DateField(null=True, blank=True, help_text="When the work was finished (closes the constraint on this date)")
    completed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    completion_note = models.TextField(blank=True, help_text="Evidence of completion (becomes the constraint's closing evidence)")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [models.UniqueConstraint(fields=["project", "number"], name="one_task_number_per_project")]
        indexes = [models.Index(fields=["project", "status"]), models.Index(fields=["assignee", "status"])]

    @property
    def is_open(self):
        return self.status in ("open", "in_progress")

    def __str__(self):
        return f"{self.number} {self.title}"


class SubTask(models.Model):
    """Part of a task given to one person (6.17). The task's progress is the weighted average of its subtasks; the task can be
    completed once every subtask is completed."""
    STATUS = ConstraintTask.STATUS
    task = models.ForeignKey(ConstraintTask, on_delete=models.CASCADE, related_name="subtasks")
    seq = models.PositiveSmallIntegerField()
    title = models.CharField(max_length=300)
    description = models.TextField(blank=True)
    assignee = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="subtasks")
    start_date = models.DateField(null=True, blank=True)
    due_date = models.DateField(null=True, blank=True)
    weight = models.PositiveSmallIntegerField(default=1, help_text="Share of the task's work (1–100)")
    progress = models.PositiveSmallIntegerField(default=0)
    status = models.CharField(max_length=12, choices=STATUS, default="open")
    completed_date = models.DateField(null=True, blank=True)
    completed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    completion_note = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["seq", "id"]
        constraints = [models.UniqueConstraint(fields=["task", "seq"], name="one_subtask_seq_per_task")]
        indexes = [models.Index(fields=["assignee", "status"])]

    @property
    def is_open(self):
        return self.status in ("open", "in_progress")

    @property
    def number(self):
        return f"{self.task.number}.{self.seq}"


class TaskUpdate(models.Model):
    """History of a task: created, assigned, progress updates with notes, completion, cancellation."""
    task = models.ForeignKey(ConstraintTask, on_delete=models.CASCADE, related_name="updates")
    subtask = models.ForeignKey(SubTask, null=True, blank=True, on_delete=models.SET_NULL, related_name="updates")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    role = models.CharField(max_length=20, blank=True)
    at = models.DateTimeField(auto_now_add=True)
    action = models.CharField(max_length=120)
    note = models.TextField(blank=True)
    progress_from = models.PositiveSmallIntegerField(null=True, blank=True)
    progress_to = models.PositiveSmallIntegerField(null=True, blank=True)
    changes = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["-at", "-id"]
