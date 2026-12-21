"""Authentication hardening: lockout, token revocation and security event logging (OWASP A07 / A09)."""
import logging
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

log = logging.getLogger("security")


def client_ip(request):
    """Client address as seen by the trusted proxy: the NUM_PROXIES-th hop from the right of X-Forwarded-For
    (left-most values are client-controlled and must not be trusted)."""
    hops = [h.strip() for h in request.META.get("HTTP_X_FORWARDED_FOR", "").split(",") if h.strip()]
    n = settings.REST_FRAMEWORK.get("NUM_PROXIES") or 0
    if hops and n:
        return hops[-min(n, len(hops))]
    return request.META.get("REMOTE_ADDR", "") or "?"


def event(name, request=None, user=None, **extra):
    """Structured security log line — ship stdout to your SIEM."""
    ip = client_ip(request) if request is not None else "-"
    who = getattr(user, "email", None) or extra.pop("email", "-")
    log.warning("security_event=%s user=%s ip=%s %s", name, who, ip, " ".join(f"{k}={v}" for k, v in extra.items()))
    # the same event in the audit trail (Administration → Audit trail), so sign-ins and account changes can be reviewed
    try:
        from django.db import connection
        if connection.needs_rollback:   # the request's transaction already failed: keep the log line only
            return
        from apps.core.services import audit
        u = user if user is not None and getattr(user, "pk", None) else None
        note = " ".join(f"{k}={v}" for k, v in extra.items() if k != "password")[:500]
        if u is None and who != "-":
            note = f"e-mail={who} {note}".strip()
        audit(None, u, "", "auth", getattr(u, "pk", "") or "-", name.replace("_", " "), note=note)
    except Exception:   # noqa: BLE001 — logging must never break sign-in
        log.exception("audit trail write failed for %s", name)


def is_locked(user):
    return bool(user.locked_until and user.locked_until > timezone.now())


def register_failure(user, request):
    user.failed_logins += 1
    if user.failed_logins >= settings.LOGIN_MAX_FAILURES:
        user.locked_until = timezone.now() + timedelta(minutes=settings.LOGIN_LOCK_MINUTES)
        user.failed_logins = 0
        event("account_locked", request, user, minutes=settings.LOGIN_LOCK_MINUTES)
    user.save(update_fields=["failed_logins", "locked_until"])


def register_success(user):
    if user.failed_logins or user.locked_until:
        user.failed_logins, user.locked_until = 0, None
    user.last_login = timezone.now()
    user.save(update_fields=["failed_logins", "locked_until", "last_login"])


def revoke_tokens(user):
    """Blacklist every refresh token of a user (password change, reset, deactivation, sign-out everywhere)."""
    from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
    n = 0
    for t in OutstandingToken.objects.filter(user=user, expires_at__gt=timezone.now()):
        _, created = BlacklistedToken.objects.get_or_create(token=t)
        n += created
    return n


class PasswordChangeRequired:
    """DRF permission (added to the defaults): while an account still has a password set by an administrator, only the
    sign-in endpoints, the profile and the change-password call are allowed (OWASP A07)."""
    ALLOWED = ("/api/auth/",)
    message = {"detail": "Choose a new password before continuing (My profile → Change password).", "code": "password_change_required"}

    def has_permission(self, request, view):
        u = getattr(request, "user", None)
        if not u or not getattr(u, "is_authenticated", False) or not getattr(u, "must_change_password", False):
            return True
        return request.path.startswith(self.ALLOWED)

    def has_object_permission(self, request, view, obj):
        return self.has_permission(request, view)
