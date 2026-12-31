"""IPCM — Django settings. Everything environment-specific comes from environment variables (see .env.example)."""
import os
from datetime import timedelta
from pathlib import Path

import sys

import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent


def env_bool(name, default=False):
    return os.getenv(name, str(default)).lower() in ("1", "true", "yes", "on")


def env_list(name, default=""):
    return [x.strip() for x in os.getenv(name, default).split(",") if x.strip()]


DEBUG = env_bool("DJANGO_DEBUG", False)
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if not DEBUG:
        # OWASP A02/A04: never run production with a missing or shared signing key
        from django.core.exceptions import ImproperlyConfigured
        raise ImproperlyConfigured("DJANGO_SECRET_KEY must be set when DJANGO_DEBUG is off.")
    SECRET_KEY = "dev-only-insecure-key-change-me"  # nosec B105 — local DEBUG only; production refuses to start without DJANGO_SECRET_KEY
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,backend")
if os.getenv("RENDER_EXTERNAL_HOSTNAME"):
    ALLOWED_HOSTS.append(os.getenv("RENDER_EXTERNAL_HOSTNAME"))

APP_VERSION = "6.25.1"

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    "django_filters",
    "apps.accounts",
    "apps.core",
    "apps.lookahead",
    "apps.controls",
    "apps.reports",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.gzip.GZipMiddleware",          # large JSON lists ~5–10× smaller; Django's BREACH mitigation is built in
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "apps.core.middleware.SecurityHeadersMiddleware",
    "apps.core.middleware.AuditContextMiddleware",
    "apps.core.middleware.DataRevisionMiddleware",
]

ROOT_URLCONF = "config.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]
WSGI_APPLICATION = "config.wsgi.application"

if os.getenv("DB_HOST"):
    # Docker Compose: connect with the same POSTGRES_* values the db container was created with.
    # Built from parts (not a URL) so passwords containing @ : / # % ? & work unchanged.
    DATABASES = {"default": {
        "ENGINE": "django.db.backends.postgresql",
        "HOST": os.environ["DB_HOST"], "PORT": os.getenv("DB_PORT", "5432"),
        "NAME": os.getenv("POSTGRES_DB", "ipcm"), "USER": os.getenv("POSTGRES_USER", "ipcm"),
        "PASSWORD": os.getenv("POSTGRES_PASSWORD", "ipcm"), "CONN_MAX_AGE": 600,
    }}
else:
    DATABASES = {
        "default": dj_database_url.config(
            default=os.getenv("DATABASE_URL", "postgres://ipcm:ipcm@localhost:5432/ipcm"),
            conn_max_age=600,
        )
    }
DATABASES["default"]["ATOMIC_REQUESTS"] = True  # each API request commits fully or not at all (OWASP A10)

# Performance (500 concurrent users): a connection pool per process instead of one connection per thread kept open.
# Gunicorn runs WEB_CONCURRENCY processes × GUNICORN_THREADS threads (gunicorn.conf.py); the pool holds at most
# DB_POOL_MAX connections per process, so the database sees at most WEB_CONCURRENCY × DB_POOL_MAX connections per instance.
if DATABASES["default"]["ENGINE"].endswith("postgresql") and env_bool("DB_POOL", True):
    DATABASES["default"]["CONN_MAX_AGE"] = 0                      # required with a pool: connections go back to the pool
    DATABASES["default"].setdefault("OPTIONS", {})["pool"] = {
        "min_size": int(os.getenv("DB_POOL_MIN", "2")), "max_size": int(os.getenv("DB_POOL_MAX", "16")),
        "timeout": int(os.getenv("DB_POOL_TIMEOUT", "15")), "max_idle": 300}
else:
    DATABASES["default"]["CONN_HEALTH_CHECKS"] = True

# Read cache (apps.core.perf): per process, bounded; answers are tied to the data revision, so never stale after a change
CACHES = {
    "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "ipcm-default"},
    "ipcm": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "ipcm-read",
             "OPTIONS": {"MAX_ENTRIES": int(os.getenv("IPCM_READ_CACHE_ENTRIES", "600")), "CULL_FREQUENCY": 3}},
}
IPCM_READ_CACHE = env_bool("IPCM_READ_CACHE", True) and not (len(sys.argv) > 1 and sys.argv[1] == "test")
# scheduled sweep (auto-confirmation after 24 h, reminders, escalations) — background, at most every IPCM_SWEEP_SECONDS per process
IPCM_SWEEP = env_bool("IPCM_SWEEP", True) and not (len(sys.argv) > 1 and sys.argv[1] == "test")
IPCM_SWEEP_SECONDS = int(os.getenv("IPCM_SWEEP_SECONDS", "300"))

# Settings and roles are cached per process for this many seconds (0 = always read; used by the tests)
IPCM_CACHE_SECONDS = 0 if (len(sys.argv) > 1 and sys.argv[1] == "test") else int(os.getenv("IPCM_CACHE_SECONDS", "30"))

AUTH_USER_MODEL = "accounts.User"
# OWASP A07 / ASVS V2: length over complexity, block common and personal passwords
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": int(os.getenv("PASSWORD_MIN_LENGTH", "10"))}},
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LOGIN_MAX_FAILURES = int(os.getenv("LOGIN_MAX_FAILURES", "5"))
LOGIN_LOCK_MINUTES = int(os.getenv("LOGIN_LOCK_MINUTES", "15"))
ADMIN_URL = os.getenv("ADMIN_URL", "admin/").strip("/") + "/"
ADMIN_ENABLED = env_bool("ADMIN_ENABLED", True)

LANGUAGE_CODE = "en-gb"
TIME_ZONE = os.getenv("TIME_ZONE", "Asia/Riyadh")
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {"staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
            "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"}}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
# Uploads: Excel only, size-capped (see apps.core.excel.open_workbook for content checks)
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "20"))
DATA_UPLOAD_MAX_MEMORY_SIZE = MAX_UPLOAD_MB * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = MAX_UPLOAD_MB * 1024 * 1024
DATA_UPLOAD_MAX_NUMBER_FIELDS = 5000

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework_simplejwt.authentication.JWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated", "apps.accounts.security.PasswordChangeRequired"],
    "DEFAULT_PAGINATION_CLASS": "apps.core.pagination.StandardPagination",
    "PAGE_SIZE": 25,
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.AnonRateThrottle", "rest_framework.throttling.UserRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {"anon": "60/minute", "user": os.getenv("THROTTLE_USER", "1200/minute"),
                               "login": os.getenv("THROTTLE_LOGIN", "10/minute"), "refresh": "60/minute", "sensitive": "10/minute"},
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "NUM_PROXIES": int(os.getenv("NUM_PROXIES", "1")),
    "EXCEPTION_HANDLER": "apps.core.pagination.exception_handler",
}
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=int(os.getenv("JWT_ACCESS_MINUTES", "15"))),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=int(os.getenv("JWT_REFRESH_DAYS", "1"))),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,  # a stolen, already-used refresh token is useless
    "UPDATE_LAST_LOGIN": False,
    "ALGORITHM": "HS256",
    "SIGNING_KEY": os.getenv("JWT_SIGNING_KEY", SECRET_KEY),
    "AUTH_HEADER_TYPES": ("Bearer",),
}

CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS", "http://localhost:5173,http://localhost:8080")
CORS_ALLOWED_ORIGIN_REGEXES = env_list("CORS_ALLOWED_ORIGIN_REGEXES", "")
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS", "http://localhost:8080")

CORS_ALLOW_CREDENTIALS = False  # bearer tokens, no cookies → no CSRF exposure on the API
CORS_PREFLIGHT_MAX_AGE = 3600

# --- HTTP security headers (OWASP A02) -------------------------------------------
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 8 * 3600
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = env_bool("SECURE_COOKIES", True)
    CSRF_COOKIE_SECURE = env_bool("SECURE_COOKIES", True)
    SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", False)
    SECURE_REDIRECT_EXEMPT = [r"^api/health/$"]
    SECURE_HSTS_SECONDS = int(os.getenv("SECURE_HSTS_SECONDS", "0"))  # set 31536000 once HTTPS is confirmed
    SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool("SECURE_HSTS_INCLUDE_SUBDOMAINS", False)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "plain"}},
    "root": {"handlers": ["console"], "level": os.getenv("LOG_LEVEL", "INFO")},
    "loggers": {"security": {"handlers": ["console"], "level": "INFO", "propagate": False},
                "django.security": {"handlers": ["console"], "level": "WARNING", "propagate": False}},
}
