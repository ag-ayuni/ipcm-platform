from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models
from django.db.models import Q


class Role(models.Model):
    """A named set of permissions (see apps.accounts.roles). Built-in roles are seeded by migration; administrators add custom ones."""
    SCOPES = [("project", "Project role — given per project"), ("global", "Global role — applies to every project the person sees")]
    code = models.CharField(max_length=20, unique=True, help_text="Short code, capitals, e.g. QS or HSE")
    name = models.CharField(max_length=80)
    scope = models.CharField(max_length=8, choices=SCOPES, default="project")
    description = models.CharField(max_length=300, blank=True)
    permissions = models.JSONField(default=list, blank=True)
    DEPARTMENT_SCOPES = [("", "Not tied to a department"), ("member", "Works for one department on each project (e.g. Site Department)"),
                         ("head_office", "Follows one department across projects (e.g. Focal Point, Head of Department)")]
    department_scope = models.CharField(max_length=12, blank=True, choices=DEPARTMENT_SCOPES, default="",
                                        help_text="Whether people with this role are given a department")
    is_system = models.BooleanField(default=False, help_text="Built-in: seeded by IPCM; its permissions can be changed and restored to the defaults")
    is_active = models.BooleanField(default=True)
    email_notify = models.BooleanField(default=True, help_text="People with this role receive e-mail copies of their notifications")
    sort = models.PositiveSmallIntegerField(default=100)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort", "name"]

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        from . import roles
        roles.invalidate()

    def delete(self, *args, **kwargs):
        r = super().delete(*args, **kwargs)
        from . import roles
        roles.invalidate()
        return r

    def __str__(self):
        return f"{self.code} — {self.name}"


class Theme(models.TextChoices):
    HORIZON = "horizon", "Horizon (blue, light)"
    DESERT = "desert", "Desert (teal & sand, light)"


class User(AbstractUser):
    """Signs in with e-mail. `username` mirrors the e-mail so Django admin keeps working."""
    email = models.EmailField(unique=True)
    full_name = models.CharField(max_length=150)
    job_title = models.CharField(max_length=150, blank=True)
    business_unit = models.CharField(max_length=80, blank=True)
    global_role = models.CharField(max_length=20, blank=True, default="", help_text="Code of a global Role, or empty for project roles only")
    department = models.CharField(max_length=80, blank=True, help_text="Head Office Focal Point / Head of Department: the department they follow up")
    # e-mail copies of notifications: follow the role's switch (System settings), or always / never for this person
    email_notifications = models.CharField(max_length=6, default="role", choices=[("role", "Follow the role"), ("on", "Always"), ("off", "Never")])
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
        from . import roles
        return self.is_superuser or roles.has(self.global_role, "administer")

    @property
    def sees_all_projects(self):
        from . import roles
        return self.is_superuser or roles.has(self.global_role, "see_all_projects")

    def __str__(self):
        return self.full_name


class ProjectMembership(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="memberships")
    project = models.ForeignKey("core.Project", on_delete=models.CASCADE, related_name="memberships")
    role = models.CharField(max_length=20, help_text="Code of a project Role")
    department = models.CharField(max_length=80, blank=True, help_text="Site Department: the department the person works for on this project")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "project"], name="one_role_per_user_project"),
            models.UniqueConstraint(fields=["project"], condition=Q(role="PD"), name="one_pd_per_project"),
        ]
        ordering = ["project__code", "role"]

    def __str__(self):
        return f"{self.user} · {self.role} · {self.project_id}"
