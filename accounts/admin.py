from django.contrib import admin
from .models import Profile


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'is_active_staff_member', 'phone')
    list_filter = ('role', 'is_active_staff_member')
    search_fields = ('user__username', 'user__first_name', 'user__last_name')
