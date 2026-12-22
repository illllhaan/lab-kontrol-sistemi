from django.contrib import admin
from .models import FaultReport


@admin.register(FaultReport)
class FaultReportAdmin(admin.ModelAdmin):
    list_display = ('id', 'computer', 'category', 'priority', 'status', 'assigned_to', 'reported_by', 'created_at', 'resolved_at')
    list_filter = ('status', 'priority', 'category', 'computer__laboratory', 'assigned_to')
    search_fields = ('computer__code', 'description', 'technician_note')
    autocomplete_fields = ('computer', 'reported_by', 'resolved_by', 'assigned_to')
