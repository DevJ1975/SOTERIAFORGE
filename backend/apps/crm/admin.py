from django.contrib import admin

from .models import CrmEvent, Lead


@admin.register(Lead)
class LeadAdmin(admin.ModelAdmin):
    list_display = ["created_at", "name", "company", "email", "team_size", "interest"]
    search_fields = ["name", "company", "email"]
    readonly_fields = ["tenant", "marketing_opt_in_at", "created_at"]


@admin.register(CrmEvent)
class CrmEventAdmin(admin.ModelAdmin):
    list_display = ["created_at", "kind", "event_key", "attempts", "delivered_at", "last_error"]
    list_filter = ["kind", "skipped"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
