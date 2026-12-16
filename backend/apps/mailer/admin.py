from django.contrib import admin

from .models import EmailSuppression, OutboundEmail


@admin.register(OutboundEmail)
class OutboundEmailAdmin(admin.ModelAdmin):
    list_display = ["created_at", "kind", "to_email", "tenant", "status", "attempts", "last_error"]
    list_filter = ["status", "kind", "urgent"]
    search_fields = ["to_email", "message_id"]
    exclude = ["text_body", "html_body"]  # may hold a live sign-in link or code
    readonly_fields = [
        f.name for f in OutboundEmail._meta.fields if f.name not in {"text_body", "html_body"}
    ]

    def has_add_permission(self, request):
        return False


@admin.register(EmailSuppression)
class EmailSuppressionAdmin(admin.ModelAdmin):
    list_display = ["email", "reason", "detail", "created_at"]
    list_filter = ["reason"]
    search_fields = ["email"]
