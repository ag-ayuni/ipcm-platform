from django.contrib.auth import authenticate, password_validation
from rest_framework import status
from rest_framework.decorators import api_view, authentication_classes, permission_classes, throttle_classes
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from django.utils import timezone

from . import security
from .models import User

from apps.core.access import ROLE_LABELS

from .models import Theme


def me_dict(u):
    from . import roles as R
    mem = [{"project_id": m.project_id, "code": m.project.code, "name": m.project.name, "role": m.role, "role_label": ROLE_LABELS[m.role],
            "perms": sorted(R.perms(m.role))}
           for m in u.memberships.select_related("project").filter(project__is_active=True)]
    return {"id": u.id, "email": u.email, "full_name": u.full_name, "job_title": u.job_title, "business_unit": u.business_unit,
            "global_role": u.global_role, "global_role_label": ROLE_LABELS.get(u.global_role, ""), "global_perms": sorted(R.perms(u.global_role)), "theme": u.theme,
            "is_admin": u.is_admin, "sees_all_projects": u.sees_all_projects, "memberships": mem,
            "must_change_password": u.must_change_password}


GENERIC_FAIL = "E-mail or password is incorrect."


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([ScopedRateThrottle])
def login(request):
    email = str(request.data.get("email") or "").lower().strip()[:254]
    password = str(request.data.get("password") or "")[:256]
    known = User.objects.filter(email=email).first()
    if known and security.is_locked(known):
        security.event("login_blocked_locked", request, known)
        # same wording whether the account exists or not (no user enumeration)
        return Response({"detail": "Too many failed attempts. Try again later or ask an administrator."}, status=status.HTTP_429_TOO_MANY_REQUESTS)
    user = authenticate(request, username=email, password=password)
    if not user:
        if known:
            security.register_failure(known, request)
        security.event("login_failed", request, email=email or "-")
        return Response({"detail": GENERIC_FAIL}, status=status.HTTP_401_UNAUTHORIZED)
    security.register_success(user)
    security.event("login_success", request, user)
    refresh = RefreshToken.for_user(user)
    return Response({"access": str(refresh.access_token), "refresh": str(refresh), "user": me_dict(user)})


login.cls.throttle_scope = "login"


class RefreshView(TokenRefreshView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "refresh"


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([ScopedRateThrottle])
def logout(request):
    """Revoke the refresh token so it cannot be reused (works even if the access token already expired)."""
    try:
        token = RefreshToken(str(request.data.get("refresh") or ""))
        uid = token.get("user_id")
        token.blacklist()
        security.event("logout", request, User.objects.filter(pk=uid).first())
    except TokenError:
        pass
    return Response(status=status.HTTP_204_NO_CONTENT)


logout.cls.throttle_scope = "refresh"


@api_view(["GET", "PATCH"])
def me(request):
    u = request.user
    if request.method == "PATCH":
        if request.data.get("theme") in Theme.values:
            u.theme = request.data["theme"]
        if request.data.get("full_name"):
            u.full_name = str(request.data["full_name"]).strip()[:150]
        u.save()
    return Response(me_dict(u))


@api_view(["POST"])
@throttle_classes([ScopedRateThrottle])
def change_password(request):
    u = request.user
    if not u.check_password(str(request.data.get("current") or "")):
        security.event("password_change_failed", request, u)
        raise ValidationError("Your current password is not correct.")
    new = str(request.data.get("new") or "")
    if new == request.data.get("current"):
        raise ValidationError("Choose a password different from the current one.")
    try:
        password_validation.validate_password(new, u)
    except Exception as e:  # django ValidationError → DRF 400 with the validator messages
        raise ValidationError(" ".join(getattr(e, "messages", [str(e)])))
    u.set_password(new)
    u.password_changed_at = timezone.now()
    u.must_change_password = False
    u.save()
    security.revoke_tokens(u)  # sign out other sessions
    security.event("password_changed", request, u)
    refresh = RefreshToken.for_user(u)
    return Response({"detail": "Password changed.", "access": str(refresh.access_token), "refresh": str(refresh)})


change_password.cls.throttle_scope = "sensitive"
