"""Test settings: the real settings with safe defaults for env vars tests don't set."""

import os

os.environ.setdefault("DJANGO_DEBUG", "false")
os.environ.setdefault("DJANGO_SECRET_KEY", "test-secret")
os.environ.setdefault("DJANGO_ALLOWED_HOSTS", "testserver")
os.environ.setdefault("FORGE_DJANGO_ADMIN_ENABLED", "true")

from .settings import *  # noqa: E402, F403

# No collected static files in tests.
MIDDLEWARE = [m for m in MIDDLEWARE if "whitenoise" not in m]  # noqa: F405
SECURE_SSL_REDIRECT = False
# Real hashing is deliberately slow; tests only need it to round-trip.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
# Most tests act as staff without an authenticator; the MFA tests turn this on.
MFA_ENFORCED = False
# Push: tests send with `push.send_due()` themselves, never from a background thread.
PUSH_SEND_ON_COMMIT = False
