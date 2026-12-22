from django.contrib import admin
from django.urls import path
from accounts import views as account_views
from labs import views as lab_views
from faults import views as fault_views

urlpatterns = [
    path('django-admin/', admin.site.urls),

    path('login/', account_views.login_view, name='login'),
    path('logout/', account_views.logout_view, name='logout'),
    path('change-password/', account_views.change_password_view, name='change_password'),

    path('', lab_views.dashboard_view, name='dashboard'),
    path('admin-panel/', lab_views.admin_panel_view, name='admin_panel'),
    path('admin-panel/backup/', lab_views.backup_database_view, name='backup_database'),
    path('admin-panel/backup/<str:filename>/', lab_views.download_backup_view, name='download_backup'),

    path('api/labs/', lab_views.api_labs, name='api_labs'),
    path('api/labs/<int:lab_id>/computers/', lab_views.api_lab_computers, name='api_lab_computers'),
    path('api/computers/<int:computer_id>/status/', lab_views.api_update_computer_status, name='api_update_computer_status'),
    path('api/computers/positions/', lab_views.api_save_computer_positions, name='api_save_computer_positions'),
    path('api/computers/<int:computer_id>/history/', fault_views.api_computer_history, name='api_computer_history'),
    path('api/faults/', fault_views.api_faults, name='api_faults'),
    path('api/faults/<int:fault_id>/resolve/', fault_views.api_resolve_fault, name='api_resolve_fault'),
    path('api/faults/<int:fault_id>/update/', fault_views.api_update_fault, name='api_update_fault'),
    path('api/notifications/unread/', fault_views.api_unread_notifications, name='api_unread_notifications'),
    path('api/notifications/mark-read/', fault_views.api_mark_notifications_read, name='api_mark_notifications_read'),

    path('reports/faults.xlsx', fault_views.export_faults_xlsx, name='export_faults_xlsx'),
    path('reports/printable/', fault_views.printable_fault_report, name='printable_fault_report'),
]
