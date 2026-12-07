"""Info goes to stdout and warnings to stderr, since Railway shows stderr as errors."""

import logging

from django.conf import settings

from forge.logs import BelowWarning


def test_info_is_kept_off_stderr():
    record = logging.LogRecord("x", logging.INFO, __file__, 1, "hi", None, None)
    warning = logging.LogRecord("x", logging.WARNING, __file__, 1, "uh oh", None, None)
    assert BelowWarning().filter(record) and not BelowWarning().filter(warning)
    handlers = settings.LOGGING["handlers"]
    assert handlers["stdout"]["stream"] == "ext://sys.stdout"
    assert handlers["stderr"]["level"] == "WARNING"


def test_disallowed_host_probes_are_not_logged_as_errors():
    logger = settings.LOGGING["loggers"]["django.security.DisallowedHost"]
    assert logger == {"handlers": ["null"], "propagate": False}
