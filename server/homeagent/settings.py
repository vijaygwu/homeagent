"""Settings for every M0 environment. All values come from the environment."""

import os
from datetime import timedelta
from typing import Any

SECRET_KEY = os.environ["HA_SECRET_KEY"]

# DEBUG is False everywhere in M0. TESTING is read from child 2 onwards.
DEBUG = False
TESTING = os.environ.get("HA_TESTING") == "1"

ALLOWED_HOSTS = ["localhost", "127.0.0.1", "server", "web"]
CSRF_TRUSTED_ORIGINS = [
    f"http://localhost:{os.environ.get('HA_WEB_PORT', '5173')}",
    "http://web:5173",
]

ROOT_URLCONF = "homeagent.urls"
WSGI_APPLICATION = "homeagent.wsgi.application"
USE_TZ = True
TIME_ZONE = "UTC"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# "ninja" must be listed, or its export_openapi_schema command is not found.
INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "ninja",
    "axes",
    "accounts",
    "tenancy",
    "actions",
    "audit",
    "ledger",
    "agents",
    "portal",
    "packets",
    "documents",
    "world",
]

# No axes middleware: with it installed, lockout is answered before the view.
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
]


def _database(user: str, password: str, atomic_requests: bool) -> dict[str, Any]:
    return {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("HA_DB_NAME", "homeagent"),
        "USER": user,
        "PASSWORD": password,
        "HOST": "db",
        "PORT": "5432",
        # ATOMIC_REQUESTS is a per-database setting; a top-level one is ignored.
        "ATOMIC_REQUESTS": atomic_requests,
    }


DATABASES = {
    "default": _database("homeagent_app", os.environ["HA_DB_APP_PASSWORD"], True),
}
# Only the tools container is given the owner's password. The running server
# has no "owner" alias, so it cannot act as the role that owns the fence.
if os.environ.get("HA_DB_OWNER_PASSWORD"):
    DATABASES["owner"] = _database(
        "homeagent_owner", os.environ["HA_DB_OWNER_PASSWORD"], False
    )

# Sessions and CSRF. M0 has no TLS, so the cookies cannot be marked Secure.
SESSION_COOKIE_SECURE = False
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 43200
CSRF_COOKIE_SECURE = False
# The screens read the token from the cookie and send it back as a header.
CSRF_COOKIE_HTTPONLY = False
CSRF_FAILURE_VIEW = "accounts.views.csrf_failure"

# 2 MiB. A bank statement of 500 lines must fit, and the same text is up to
# three times as large when a client writes its characters as JSON escapes.
DATA_UPLOAD_MAX_MEMORY_SIZE = 2_097_152

# Sign-in
AUTH_USER_MODEL = "accounts.StaffUser"
AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",
    "accounts.backends.StaffBackend",
    "portal.backends.PortalBackend",
]
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 12},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Lockout: five failures per email lock it for 15 minutes.
AXES_FAILURE_LIMIT = 5
AXES_COOLOFF_TIME = timedelta(minutes=15)
AXES_LOCKOUT_PARAMETERS = ["username"]
AXES_RESET_ON_SUCCESS = True
# The login endpoint calls authenticate(request, username=...); without this
# axes looks for the user model's USERNAME_FIELD ("email") and records nothing.
AXES_USERNAME_FORM_FIELD = "username"
SILENCED_SYSTEM_CHECKS = ["axes.W002", "axes.W006"]

# The model the invoice agent calls, kept as a setting so that the same test
# can be rerun on another model. `stand-in` names the stand-in, which calls
# nothing; it is never the default.
INVOICE_AGENT_MODEL = os.environ.get("HA_INVOICE_AGENT_MODEL") or "claude-opus-5-5"

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "WARNING"},
}
