from django.contrib import admin
from .models import Computer, Laboratory


@admin.register(Laboratory)
class LaboratoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'floor', 'created_at')
    search_fields = ('name', 'floor')


@admin.register(Computer)
class ComputerAdmin(admin.ModelAdmin):
    list_display = ('code', 'laboratory', 'status', 'row_no', 'column_no', 'last_checked_at', 'next_maintenance_at')
    list_filter = ('laboratory', 'status')
    search_fields = ('code', 'serial_number', 'notes', 'location_note')
