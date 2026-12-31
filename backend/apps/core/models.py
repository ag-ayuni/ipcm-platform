from django.conf import settings
import copy
import threading
import time

from django.db import models
from django.utils import timezone


SCHEDULES = [("int", "Internal (Al-Ayuni)"), ("ext", "External (Client)")]
SCHEDULE_VIEWS = [("both", "Internal and External"), ("int", "Internal only"), ("ext", "External only")]


class Project(models.Model):
    code = models.CharField(max_length=12, unique=True)
    erp_no = models.CharField("ERP project no.", max_length=30, blank=True)
    name = models.CharField(max_length=200)
    business_unit = models.CharField(max_length=80, default="Infrastructure BU")
    client = models.CharField(max_length=120, blank=True)
    location = models.CharField(max_length=120, blank=True)
    is_active = models.BooleanField(default=True)
    # look-ahead import lock (PCM imports once; PD may re-import or unlock)
    import_locked = models.BooleanField(default=False)
    locked_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    locked_at = models.DateTimeField(null=True, blank=True)
    first_week = models.DateField(null=True, blank=True, help_text="Week of the current 4-week look-ahead")
    lookahead_file = models.CharField(max_length=255, blank=True)
    schedule_view = models.CharField("Schedules shown", max_length=4, choices=SCHEDULE_VIEWS, default="both",
                                     help_text="Which work activities the project shows: Al-Ayuni internal, client / external, or both")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} · {self.name}"


class LookupList(models.Model):
    GROUPS = [("la", "Look-ahead register"), ("ctl", "Constraint management"), ("gen", "Organisation & general")]
    key = models.SlugField(max_length=40, unique=True)
    label = models.CharField(max_length=80)
    group = models.CharField(max_length=6, choices=GROUPS)
    used_in = models.CharField(max_length=200, blank=True)
    locked = models.BooleanField(default=False, help_text="Values drive calculations: no add/rename/delete")
    classified = models.BooleanField(default=False, help_text="Values carry a classification (review codes)")
    sort = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort", "label"]

    def __str__(self):
        return self.label


def empty_list():
    return []


class LookupValue(models.Model):
    CLASSES = [("", "—"), ("ok", "Approved"), ("resub", "Resubmission required"), ("ur", "Under review"), ("cancel", "Cancelled — excluded")]
    list = models.ForeignKey(LookupList, on_delete=models.CASCADE, related_name="values")
    value = models.CharField(max_length=200)
    description = models.CharField(max_length=300, blank=True)
    classification = models.CharField(max_length=8, choices=CLASSES, blank=True)
    aliases = models.JSONField(default=empty_list, blank=True, help_text="Other names that mean this value in files and forms (e.g. Engineering → Technical)")
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    added_on_project = models.ForeignKey(Project, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["list", "sort_order", "value"]
        constraints = [models.UniqueConstraint(fields=["list", "value"], name="unique_value_per_list")]

    def _changed(self):
        if self.list.key == "action_by":
            from . import departments
            departments.invalidate()

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        self._changed()

    def delete(self, *args, **kwargs):
        out = super().delete(*args, **kwargs)
        self._changed()
        return out

    def __str__(self):
        return self.value


MONEY_SCALES = [("auto", "Automatic — M from one million, K from one thousand, otherwise the amount"),
                ("K", "Thousands (K) only"), ("M", "Millions (M) only"), ("full", "Full amount, to the riyal")]


class SystemSetting(models.Model):
    """Singleton (pk=1) with settings shared by every project."""
    weeks_4w = models.PositiveSmallIntegerField(default=4)
    weeks_4m = models.PositiveSmallIntegerField(default=17)
    risk_medium = models.DecimalField(max_digits=16, decimal_places=2, default=500_000)
    risk_high = models.DecimalField(max_digits=16, decimal_places=2, default=2_000_000)
    risk_critical = models.DecimalField(max_digits=16, decimal_places=2, default=5_000_000)
    allow_team_add_values = models.BooleanField(default=True)
    department_map = models.JSONField(default=dict, blank=True, help_text="Constraint column → responsible department (System settings → Constraint departments)")
    due_soon_days = models.PositiveSmallIntegerField(default=30)
    case_stale_days = models.PositiveSmallIntegerField(default=7, help_text="Warn when an acceptance case waits longer than this")
    # Display currency: amounts are stored in SAR; USD is shown by converting with usd_rate (SAR per 1 USD)
    currency = models.CharField(max_length=3, choices=[("SAR", "Saudi Riyal"), ("USD", "US Dollar")], default="SAR")
    usd_rate = models.DecimalField(max_digits=10, decimal_places=4, default=3.75)
    money_scale = models.CharField(max_length=4, default="auto", choices=MONEY_SCALES,
                                   help_text="How amounts are shown: auto (M / K / riyals by size), K only, M only, or the full amount to the riyal")
    # Constraint management & CPM
    clearance_buffer_days = models.PositiveSmallIntegerField(default=7, help_text="Required clearance date = this many days before the planned start")
    near_critical_days = models.PositiveSmallIntegerField(default=10, help_text="Near-critical: “Critical” value above the critical limit by up to this many")
    critical_limit = models.SmallIntegerField(default=2, help_text="An activity is critical when the master schedule “Critical” (total float, days) is at or below this number")
    # Planning & look-ahead
    week_start_day = models.PositiveSmallIntegerField(default=5, help_text="First day of a look-ahead week: 0 = Monday … 5 = Saturday, 6 = Sunday")
    same_date_precedence = models.CharField(max_length=6, default="4w", choices=[("4w", "4-week look-ahead"), ("4m", "4-month look-ahead"), ("latest", "Latest import")],
                                            help_text="Which look-ahead governs readiness when a week and a month have the same data date")
    register_scope = models.CharField(max_length=4, default="both", choices=[("both", "4-week and 4-month plans"), ("4w", "4-week plan only"), ("4m", "4-month plan only")],
                                      help_text="Which current plans feed the Controlled / Uncontrolled activities into the constraint register")
    require_action_dates = models.BooleanField(default=False, help_text="Every ticked constraint needs its action date before the PCM submits or the PD approves")
    block_no_issue_constraints = models.BooleanField(default=True, help_text="Forms refuse readiness “No Issue” while a constraint is ticked")
    lock_master_after_import = models.BooleanField(default=True, help_text="The master schedule import locks for the PCM after each import")
    la_require_remarks_action_date = models.BooleanField(default=False, help_text="Look-ahead imports stop when a constraint ticked on a Controlled or Uncontrolled activity has no remarks or no action date of its own")
    crr_target = models.PositiveSmallIntegerField(default=80, help_text="Target constraint removal rate (%) on the performance page — Last Planner® practice aims at 80% or more")
    la_4m_data_date_check = models.BooleanField(default=True, help_text="4-month look-ahead imports need a data date, and every Action Date must be on or after it")
    # Excel imports (every file type: master schedule and look-aheads)
    import_skip_hidden_sheets = models.BooleanField(default=True, help_text="Read only visible sheets; hidden sheets are ignored")
    import_skip_hidden_columns = models.BooleanField(default=True, help_text="Read only visible columns; hidden columns are ignored")
    # Import & data rules per file type (see apps.core.datarules): duplicates, rows with errors, required fields, checks
    import_rules = models.JSONField(default=dict, blank=True)
    # Workflow timings (Roles & Responsibilities matrix) — Reference data → Workflow & reminders
    ni_confirm_hours = models.PositiveSmallIntegerField(default=24, help_text="The PM classifies No Issue activities within this many hours of the request")
    ni_auto_confirm = models.BooleanField(default=True, help_text="No Issue activities left unclassified at the deadline are Confirmed automatically")
    la_confirm_hours = models.PositiveSmallIntegerField(default=24, help_text="The PD confirms the look-ahead within this many hours of the request")
    not_ours_days = models.PositiveSmallIntegerField(default=3, help_text="A department may ask Not Our Responsibility within this many days of receiving a constraint")
    reminder_days = models.JSONField(default=list, blank=True, help_text="Reminders this many days before the required date; the smallest is the final one (also to the Focal Point). Default 7 and 1")
    overdue_escalation_days = models.PositiveSmallIntegerField(default=1, help_text="The Head of Department is notified this many days after the required date")
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def reminders(self):
        """Reminder days, largest first (default 7, 1)."""
        v = sorted({int(x) for x in (self.reminder_days or [7, 1]) if str(x).isdigit() and 0 <= int(x) <= 90}, reverse=True)
        return v or [7, 1]

    # Read on almost every request: kept per process for CACHE_SECONDS (and refreshed at once in the process that saves it).
    CACHE_SECONDS = 30
    _cached = None
    _cached_at = 0.0
    _lock = threading.Lock()

    @classmethod
    def get(cls):
        now = time.monotonic()
        with cls._lock:
            if cls._cached is not None and now - cls._cached_at < getattr(settings, "IPCM_CACHE_SECONDS", cls.CACHE_SECONDS):
                return copy.deepcopy(cls._cached)        # callers may change and save their copy
        obj, _ = cls.objects.get_or_create(pk=1)
        with cls._lock:
            cls._cached, cls._cached_at = copy.deepcopy(obj), now
        return obj

    @classmethod
    def invalidate(cls):
        with cls._lock:
            cls._cached = None

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        SystemSetting.invalidate()


class DataRevision(models.Model):
    """Singleton (pk=1): bumped by every change, so cached read answers (apps.core.perf) are never older than the last change."""
    rev = models.BigIntegerField(default=0)


class EmailSetting(models.Model):
    """Singleton (pk=1): outgoing mail (SMTP) for e-mail copies of in-app notifications. Administrators only — never sent to other users."""
    SECURITY = [("starttls", "STARTTLS (usually port 587)"), ("ssl", "SSL/TLS (usually port 465)"), ("none", "None (port 25, internal relay only)")]
    enabled = models.BooleanField(default=False, help_text="Send an e-mail copy of notifications to the selected roles")
    host = models.CharField(max_length=255, blank=True)
    port = models.PositiveIntegerField(default=587)
    security = models.CharField(max_length=8, choices=SECURITY, default="starttls")
    username = models.CharField(max_length=255, blank=True)
    password_enc = models.TextField(blank=True, help_text="Encrypted with a key derived from DJANGO_SECRET_KEY; never returned by the API")
    from_email = models.EmailField(blank=True)
    from_name = models.CharField(max_length=100, default="IPCM")
    reply_to = models.EmailField(blank=True)
    timeout = models.PositiveSmallIntegerField(default=20)
    app_url = models.URLField(blank=True, help_text="Address of IPCM, used for the links in e-mails, e.g. https://ayn-ipcm.onrender.com")
    min_level = models.CharField(max_length=8, default="info", choices=[("info", "All notifications"), ("warning", "Warnings and urgent only"), ("danger", "Urgent only")])
    last_test_at = models.DateTimeField(null=True, blank=True)
    last_test_ok = models.BooleanField(null=True)
    last_test_message = models.TextField(blank=True)
    last_sent_at = models.DateTimeField(null=True, blank=True)
    last_error_at = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    @classmethod
    def get(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class Notification(models.Model):
    LEVELS = [("info", "Info"), ("success", "Success"), ("warning", "Warning"), ("danger", "Danger")]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    project = models.ForeignKey(Project, null=True, blank=True, on_delete=models.CASCADE)
    level = models.CharField(max_length=8, choices=LEVELS, default="info")
    title = models.CharField(max_length=200)
    body = models.CharField(max_length=500, blank=True)
    link = models.CharField(max_length=200, blank=True)
    cc = models.BooleanField(default=False, help_text="For information and follow-up (CC); otherwise the person is expected to act (To)")
    EMAIL = [("", "—"), ("simulated", "E-mail off — would be sent"), ("skipped", "No e-mail for this person"), ("queued", "Sending"), ("sent", "E-mail sent"),
             ("failed", "E-mail failed")]
    email_status = models.CharField(max_length=10, blank=True, choices=EMAIL, db_index=True)
    email_to = models.CharField(max_length=254, blank=True)
    email_note = models.CharField(max_length=300, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "is_read"])]


class AuditLog(models.Model):
    """Audit trail — one append-only history table for every entity: activities, constraints, logs, cases, imports, lookups,
    settings, users and sign-in events. Each entry stores who, when, from where (IP), what changed (old → new) and a SHA-256
    hash chained to the previous entry, so any later edit or deletion of a stored entry is detected by `verify_chain()`.
    Entries outlive the project and the user they refer to (codes and names are copied)."""
    project = models.ForeignKey(Project, null=True, blank=True, on_delete=models.SET_NULL)
    project_code = models.CharField(max_length=20, blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    user_name = models.CharField(max_length=150, blank=True)
    role = models.CharField(max_length=8, blank=True)
    entity = models.CharField(max_length=30)
    entity_id = models.CharField(max_length=40)
    action = models.CharField(max_length=80)
    changes = models.JSONField(default=list, blank=True)
    note = models.TextField(blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=200, blank=True)
    prev_hash = models.CharField(max_length=64, blank=True)
    hash = models.CharField(max_length=64, blank=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["entity", "entity_id"]), models.Index(fields=["created_at"]), models.Index(fields=["project", "created_at"])]

    def save(self, *args, **kwargs):
        if self.pk and AuditLog.objects.filter(pk=self.pk).exists():
            raise PermissionError("Audit trail entries cannot be changed.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("Audit trail entries cannot be deleted.")


class ImportBatch(models.Model):
    KINDS = [("ms", "Master schedule"), ("4w", "4-week look-ahead"), ("4m", "4-month look-ahead"), ("la", "Look-ahead (before 4.0)")]
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="imports")
    kind = models.CharField(max_length=4, choices=KINDS)
    file_name = models.CharField(max_length=255)
    mode = models.CharField(max_length=10)
    rows = models.PositiveIntegerField(default=0)
    added = models.PositiveIntegerField(default=0)
    updated = models.PositiveIntegerField(default=0)
    missing = models.PositiveIntegerField(default=0)
    details = models.JSONField(default=dict, blank=True)
    imported_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class NoticeLog(models.Model):
    """Reminders and escalation notices already sent (so the scheduled sweep sends each one once)."""
    kind = models.CharField(max_length=20)
    key = models.CharField(max_length=80)
    sent_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["kind", "key"], name="one_notice_per_kind_key")]


class SweepState(models.Model):
    """One row: when the scheduled sweep (auto-confirmations, reminders, escalations) last ran."""
    last_run = models.DateTimeField(null=True, blank=True)
    last_result = models.JSONField(default=dict, blank=True)
