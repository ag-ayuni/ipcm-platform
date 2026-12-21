from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models
from django.db.models import Q


class GlobalRole(models.TextChoices):
    NONE = "", "None — project roles only"
    VP = "VP", "VP of Project Management"
    CEO = "CEO", "CEO — Infrastructure BU"
    BOARD = "BOARD", "Board of Directors"
    HQ = "HQ", "HQ viewer"
    ADMIN = "ADMIN", "System administrator"


class ProjectRole(models.TextChoices):
    PD = "PD", "Project Director"
    PCM = "PCM", "PCM — Project Controls"
    ENG = "ENG", "Engineering coordinator"
    PROC = "PROC", "Procurement officer"
    VIEW = "VIEW", "Project viewer"


class Theme(models.TextChoices):
    HORIZON = "horizon", "Horizon (blue, light)"
    DESERT = "desert", "Desert (teal & sand, light)"


class User(AbstractUser):
    """Signs in with e-mail. `username` mirrors the e-mail so Django admin keeps working."""
    email = models.EmailField(unique=True)
    full_name = models.CharField(max_length=150)
    job_title = models.CharField(max_length=150, blank=True)
    business_unit = models.CharField(max_length=80, blank=True)
    global_role = models.CharField(max_length=10, choices=GlobalRole.choices, blank=True, default="")
    theme = models.CharField(max_length=12, choices=Theme.choices, default=Theme.HORIZON)
    # brute-force protection (OWASP A07): consecutive failed sign-ins and temporary lock
    failed_logins = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    password_changed_at = models.DateTimeField(null=True, blank=True)
    # set when an administrator sets the password (a temporary one): the person must choose their own before anything else
    must_change_password = models.BooleanField(default=False)

    objects = UserManager()
    REQUIRED_FIELDS = ["email", "full_name"]

    class Meta:
        ordering = ["full_name"]

    def save(self, *args, **kwargs):
        self.email = (self.email or "").lower().strip()
        self.username = self.email or self.username
        if not self.full_name:
            self.full_name = self.get_full_name() or self.email
        super().save(*args, **kwargs)

    @property
    def is_admin(self):
        return self.global_role == GlobalRole.ADMIN or self.is_superuser

    @property
    def sees_all_projects(self):
        return self.global_role in {GlobalRole.VP, GlobalRole.CEO, GlobalRole.BOARD, GlobalRole.HQ, GlobalRole.ADMIN} or self.is_superuser

    def __str__(self):
        return self.full_name


class ProjectMembership(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="memberships")
    project = models.ForeignKey("core.Project", on_delete=models.CASCADE, related_name="memberships")
    role = models.CharField(max_length=6, choices=ProjectRole.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "project"], name="one_role_per_user_project"),
            models.UniqueConstraint(fields=["project"], condition=Q(role="PD"), name="one_pd_per_project"),
        ]
        ordering = ["project__code", "role"]

    def __str__(self):
        return f"{self.user} · {self.role} · {self.project_id}"
