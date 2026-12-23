"""Settings for the laptop's stack and for a hosted copy. All values come
from the environment.

Five variables are for a hosted copy: HA_DB_HOST, HA_PUBLIC_HOSTS,
HA_PUBLIC_ORIGINS, HA_HTTPS and HA_SCREENS_DIR
(docs/specs/h1-demo-hosting.md). Each is optional, an empty value is as an
unset one, and with none of them set every setting is what the laptop's
stack has always had. A value that breaks its rule stops the settings with
ImproperlyConfigured, which names the variable and never repeats the value.
"""

import os
import re
from datetime import timedelta
from pathlib import Path
from typing import Any

from django.core.exceptions import ImproperlyConfigured

SECRET_KEY = os.environ["HA_SECRET_KEY"]

# DEBUG is False everywhere in M0. TESTING is read from child 2 onwards.
DEBUG = False
TESTING = os.environ.get("HA_TESTING") == "1"
# Whether a staff member may add and withdraw an inspection photograph
# (inspections/commands). On only where HA_PHOTOGRAPH_UPLOADS is 1, which
# the laptop's stack sets; unset, empty and anything else are off. A hosted
# copy never has it on: HA_HTTPS=1 refuses it, below.
PHOTOGRAPH_UPLOADS = os.environ.get("HA_PHOTOGRAPH_UPLOADS") == "1"
# Whether a person may record a document (documents/commands/record_document.py)
# and have a pasted text split into sections (onboarding/api.py). On only
# where HA_DOCUMENT_ENTRY is 1, which the laptop's stack sets; unset, empty
# and anything else are off. A hosted copy never has it on: HA_HTTPS=1
# refuses it, below. The system's own load of documents never asks it. Where
# it is off homeagent/middleware.py refuses a person's document before its text
# is read, so that the audit log keeps none of it.
DOCUMENT_ENTRY = os.environ.get("HA_DOCUMENT_ENTRY") == "1"


def _assistant_stand_in() -> bool:
    """Whether an owner's question is answered inside its own request by the
    homeowner assistant's stand-in, which calls no model: on where
    HA_ASSISTANT_STAND_IN is unset, empty or 1, and off where it is 0, when
    the assistant's runner answers. Nothing else is a value of it."""
    value = os.environ.get("HA_ASSISTANT_STAND_IN", "")
    if value not in ("", "0", "1"):
        raise ImproperlyConfigured(
            "HA_ASSISTANT_STAND_IN is not empty, not the digit zero and not "
            "the digit one"
        )
    return value != "0"


# A hosted copy never has it off: HA_HTTPS=1 refuses it, below.
ASSISTANT_STAND_IN = _assistant_stand_in()


def _architectural_stand_in() -> bool:
    """Whether an owner's request to change a home is read inside its own
    request by the architectural request agent's stand-in, which calls no
    model: on where HA_ARCHITECTURAL_STAND_IN is unset, empty or 1, and off
    where it is 0, when the agent's own command reads one. Nothing else is a
    value of it."""
    value = os.environ.get("HA_ARCHITECTURAL_STAND_IN", "")
    if value not in ("", "0", "1"):
        raise ImproperlyConfigured(
            "HA_ARCHITECTURAL_STAND_IN is not empty, not the digit zero and "
            "not the digit one"
        )
    return value != "0"


# A hosted copy never has it off: HA_HTTPS=1 refuses it, below.
ARCHITECTURAL_STAND_IN = _architectural_stand_in()


def _onboarding_stand_in() -> bool:
    """Whether the documents of an association are read for its rule sheet
    inside the request that asks for it, by the onboarding agent's stand-in,
    which calls no model: on where HA_ONBOARDING_STAND_IN is unset, empty or
    1, and off where it is 0, when nothing reads them until the third build.
    Nothing else is a value of it."""
    value = os.environ.get("HA_ONBOARDING_STAND_IN", "")
    if value not in ("", "0", "1"):
        raise ImproperlyConfigured(
            "HA_ONBOARDING_STAND_IN is not empty, not the digit zero and not "
            "the digit one"
        )
    return value != "0"


# A hosted copy never has it off: HA_HTTPS=1 refuses it, below.
ONBOARDING_STAND_IN = _onboarding_stand_in()

ALLOWED_HOSTS = ["localhost", "127.0.0.1", "server", "web"]
CSRF_TRUSTED_ORIGINS = [
    f"http://localhost:{os.environ.get('HA_WEB_PORT', '5173')}",
    "http://web:5173",
]

# A hosted copy. A host name holds letters, digits, hyphens and dots only
# and does not begin with a dot, so that `*` and a pattern are refused: a
# hosted copy answers to the names it was given. An origin is a scheme, such
# a name in lower case, as a browser sends it, and at most a colon and a
# port: no path, no query and no trailing slash.
_host_name = re.compile(r"[A-Za-z0-9-][A-Za-z0-9.-]*")
_origin = re.compile(r"https?://[a-z0-9-][a-z0-9.-]*(:[0-9]{1,5})?")
# What the secrets of .env.example begin with. They are in git.
_development_secret = "dev-only-"
_secrets = (
    "HA_SECRET_KEY",
    "HA_DB_APP_PASSWORD",
    "HA_DB_OWNER_PASSWORD",
    "HA_STAFF_PASSWORD",
)


def _items(name: str, shape: re.Pattern[str], rule: str) -> list[str]:
    """The items of a variable that holds a list separated by commas, each
    stripped, an empty one skipped. One of another shape stops the settings."""
    items = [item.strip() for item in os.environ.get(name, "").split(",")]
    items = [item for item in items if item]
    if not all(shape.fullmatch(item) for item in items):
        raise ImproperlyConfigured(f"{name} holds an item that is not {rule}")
    return items


def _https() -> bool:
    """Whether HA_HTTPS is 1. Unset, empty and 0 are off; nothing else is a
    value of it."""
    value = os.environ.get("HA_HTTPS", "")
    if value not in ("", "0", "1"):
        raise ImproperlyConfigured(
            "HA_HTTPS is not empty, not the digit zero and not the digit one"
        )
    return value == "1"


def _refuse_on_a_host() -> None:
    """What a copy on the internet must not run on: a secret that is in git,
    a key that can spend, a key that sends an eval's calls to be read
    elsewhere, the switch that is for tests alone, the switch that
    lets a person add a photograph, the one that lets a person record a
    document, and a homeowner assistant, an architectural request agent or an
    onboarding agent that waits for a runner."""
    for name in _secrets:
        if os.environ.get(name, "").startswith(_development_secret):
            raise ImproperlyConfigured(
                f"{name} is a development secret, which begins "
                f"{_development_secret}; HA_HTTPS=1 refuses it"
            )
    if os.environ.get("ANTHROPIC_API_KEY"):
        raise ImproperlyConfigured(
            "ANTHROPIC_API_KEY is set; HA_HTTPS=1 refuses it, since no key "
            "goes on a host"
        )
    if os.environ.get("BRAINTRUST_API_KEY"):
        raise ImproperlyConfigured(
            "BRAINTRUST_API_KEY is set; HA_HTTPS=1 refuses it, since no key "
            "goes on a host"
        )
    if TESTING:
        raise ImproperlyConfigured(
            "HA_TESTING is 1; HA_HTTPS=1 refuses it, since it opens a "
            "command and a way to the model that are for tests alone"
        )
    if PHOTOGRAPH_UPLOADS:
        raise ImproperlyConfigured(
            "HA_PHOTOGRAPH_UPLOADS is 1; HA_HTTPS=1 refuses it, since a "
            "hosted copy takes in no photograph from a person"
        )
    if DOCUMENT_ENTRY:
        raise ImproperlyConfigured(
            "HA_DOCUMENT_ENTRY is 1; HA_HTTPS=1 refuses it, since a hosted "
            "copy takes in no document from a person"
        )
    if not ASSISTANT_STAND_IN:
        raise ImproperlyConfigured(
            "HA_ASSISTANT_STAND_IN is 0; HA_HTTPS=1 refuses it, since a "
            "hosted copy runs no worker to answer an owner's question"
        )
    if not ARCHITECTURAL_STAND_IN:
        raise ImproperlyConfigured(
            "HA_ARCHITECTURAL_STAND_IN is 0; HA_HTTPS=1 refuses it, since a "
            "hosted copy runs no worker to read an owner's request"
        )
    if not ONBOARDING_STAND_IN:
        raise ImproperlyConfigured(
            "HA_ONBOARDING_STAND_IN is 0; HA_HTTPS=1 refuses it, since a "
            "hosted copy runs no worker to read an association's documents"
        )


def _screens_dir() -> Path | None:
    """The folder of HA_SCREENS_DIR, which must be an absolute path, or None."""
    value = os.environ.get("HA_SCREENS_DIR")
    if not value:
        return None
    if not Path(value).is_absolute():
        raise ImproperlyConfigured("HA_SCREENS_DIR is not an absolute path")
    return Path(value)


# HA_HTTPS=1 is a copy behind a host's edge, which serves HTTPS: the cookies
# are marked Secure, the local names are left out, and the development
# secrets, a model key, a Braintrust key, the testing switch, the switches
# for photographs and for documents, and the assistant, the architectural
# request agent or the onboarding agent without its stand-in are refused.
# Nothing here redirects to HTTPS or trusts a header of a proxy: the server
# itself sees plain HTTP, and a redirect would turn the host's health check
# away.
_hosted = _https()
if _hosted:
    _refuse_on_a_host()
    ALLOWED_HOSTS = []
    CSRF_TRUSTED_ORIGINS = []
ALLOWED_HOSTS += _items(
    "HA_PUBLIC_HOSTS",
    _host_name,
    "a host name: letters, digits, hyphens and dots only, and no dot first",
)
CSRF_TRUSTED_ORIGINS += _items(
    "HA_PUBLIC_ORIGINS",
    _origin,
    "an origin: https or http, a colon and two slashes, a host name in lower "
    "case and at most a colon and a port, with no path and no trailing slash",
)

# The folder that holds the built screens, which homeagent/screens.py serves,
# or None, and then no screens are served.
SCREENS_DIR = _screens_dir()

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
    "vendorportal",
    "packets",
    "documents",
    "vendors",
    "signoffs",
    "inspections",
    "correspondence",
    "assistant",
    "architectural",
    "onboarding",
    "reserves",
    "work",
    "world",
]

# No axes middleware: with it installed, lockout is answered before the view.
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    # Where it stands here does not keep a body unread: ninja's own forgery
    # check reads a form's fields, and the middleware empties `request.POST`
    # before it calls that check.
    "homeagent.middleware.DocumentEntryOff",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
]


def _database(user: str, password: str, atomic_requests: bool) -> dict[str, Any]:
    return {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("HA_DB_NAME", "homeagent"),
        "USER": user,
        "PASSWORD": password,
        # HA_DB_HOST names the database's host on a hosted copy.
        "HOST": os.environ.get("HA_DB_HOST") or "db",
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

# Sessions and CSRF. The laptop's stack has no TLS, so its cookies cannot be
# marked Secure. A hosted copy's are: HA_HTTPS=1 marks both.
SESSION_COOKIE_SECURE = _hosted
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 43200
CSRF_COOKIE_SECURE = _hosted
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
    "vendorportal.backends.VendorBackend",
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
# The model the lender questionnaire agent calls, kept as a setting for the
# same reason. `stand-in` is never the default here either.
LENDER_AGENT_MODEL = os.environ.get("HA_LENDER_AGENT_MODEL") or "claude-opus-5-5"
# The model the board report agent calls, with the same default, read and
# passed to the containers as the lender questionnaire agent's is.
REPORT_AGENT_MODEL = os.environ.get("HA_REPORT_AGENT_MODEL") or "claude-opus-5-5"
# The model the Inspection agent calls to read a photograph, with the same
# default, read and passed to the containers as the other agents' are. A
# model with no row in the table of pictures is sent none.
INSPECTION_AGENT_MODEL = (
    os.environ.get("HA_INSPECTION_AGENT_MODEL") or "claude-opus-5-5"
)
# The model the Owner reply agent calls to draft a reply to an owner's
# email, with the same default, read and passed to the containers as the
# other agents' are.
OWNER_REPLY_AGENT_MODEL = (
    os.environ.get("HA_OWNER_REPLY_AGENT_MODEL") or "claude-opus-5-5"
)
# The model the homeowner assistant calls to pick what answers an owner's
# question, with the same default, read and passed to the containers as the
# other agents' are.
HOMEOWNER_ASSISTANT_MODEL = (
    os.environ.get("HA_HOMEOWNER_ASSISTANT_MODEL") or "claude-opus-5-5"
)
# The model the architectural request agent calls to find what an
# association's documents say of a request to change a home, with the same
# default, read and passed to the containers as the other agents' are.
ARCHITECTURAL_AGENT_MODEL = (
    os.environ.get("HA_ARCHITECTURAL_AGENT_MODEL") or "claude-opus-5-5"
)
# Where the worker of the work that starts by itself finds Temporal's
# server (docs/specs/s2-work-on-temporal.md): the development stack's own
# service unless set. Only `manage.py work` reads it. The app never does,
# and a hosted copy runs no worker: the command refuses to start there.
TEMPORAL_ADDRESS = os.environ.get("HA_TEMPORAL_ADDRESS") or "temporal:7233"
# The Braintrust project an eval's run on `dev` is traced to, when a
# Braintrust key is set as well (agents/tracing.py). It has no default: with
# no name here nothing is traced.
BRAINTRUST_PROJECT = os.environ.get("HA_BRAINTRUST_PROJECT") or ""

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "WARNING"},
}
