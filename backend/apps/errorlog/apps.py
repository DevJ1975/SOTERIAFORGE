from django.apps import AppConfig


class ErrorLogConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.errorlog"
    verbose_name = "Error log"

    def ready(self):
        from django.core.signals import got_request_exception

        from .capture import on_request_exception

        got_request_exception.connect(on_request_exception, dispatch_uid="forge-error-log")
