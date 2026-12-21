"""Response hardening headers not covered by Django's SecurityMiddleware (OWASP A02), and the request context the audit
trail records (client IP and browser)."""
import contextvars

from django.conf import settings

_request_meta = contextvars.ContextVar("ipcm_request_meta", default=(None, ""))


def current_request_meta():
    """(client IP, user agent) of the request being served, or (None, "") outside a request (commands, tests)."""
    return _request_meta.get()


class AuditContextMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        from apps.accounts.security import client_ip
        ip = client_ip(request)
        token = _request_meta.set((ip if ip and ip != "?" else None, (request.META.get("HTTP_USER_AGENT") or "")[:200]))
        try:
            return self.get_response(request)
        finally:
            _request_meta.reset(token)

API_CSP = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
ADMIN_CSP = ("default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; "
             "frame-ancestors 'none'; base-uri 'self'; form-action 'self'")
PERMISSIONS = "camera=(), microphone=(), geolocation=(), payment=(), usb=(), interest-cohort=()"


class SecurityHeadersMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        self.admin_prefix = "/" + settings.ADMIN_URL

    def __call__(self, request):
        response = self.get_response(request)
        path = request.path
        response.setdefault("Permissions-Policy", PERMISSIONS)
        response.setdefault("Cross-Origin-Resource-Policy", "same-site")
        if path.startswith("/api/"):
            response.setdefault("Content-Security-Policy", API_CSP)
            # API data is personal/business data: never cache in shared or browser caches
            response.setdefault("Cache-Control", "no-store")
            response.setdefault("Pragma", "no-cache")
        elif path.startswith(self.admin_prefix):
            response.setdefault("Content-Security-Policy", ADMIN_CSP)
        if "Server" in response:
            del response["Server"]
        return response
