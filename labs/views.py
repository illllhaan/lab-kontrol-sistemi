import json
import shutil
from datetime import date
from pathlib import Path
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST
from accounts.models import UserRole
from accounts.utils import get_role, role_required
from faults.models import FaultReport, FaultStatus, FaultCategory, FaultPriority
from notifications.models import Notification
from .models import Computer, ComputerStatus, Laboratory

User = get_user_model()
OPEN_STATUSES = [FaultStatus.ACTIVE, FaultStatus.IN_PROGRESS, FaultStatus.WAITING_PART]


def _json_error(message, status=400):
    return JsonResponse({'ok': False, 'detail': message}, status=status)


def _active_fault_for(computer):
    return (
        computer.faults
        .select_related('reported_by', 'resolved_by', 'assigned_to')
        .filter(status__in=OPEN_STATUSES)
        .order_by('-created_at')
        .first()
    )


def _computer_payload(computer):
    active_fault = _active_fault_for(computer)
    payload = {
        'id': computer.id,
        'lab_id': computer.laboratory_id,
        'laboratory': computer.laboratory.name,
        'code': computer.code,
        'status': computer.status,
        'status_display': computer.get_status_display(),
        'position_x': computer.position_x,
        'position_y': computer.position_y,
        'row_no': computer.row_no,
        'column_no': computer.column_no,
        'serial_number': computer.serial_number,
        'location_note': computer.location_note,
        'notes': computer.notes,
        'last_checked_at': timezone.localtime(computer.last_checked_at).strftime('%d.%m.%Y %H:%M') if computer.last_checked_at else '-',
        'last_maintenance_at': computer.last_maintenance_at.strftime('%d.%m.%Y') if computer.last_maintenance_at else '-',
        'next_maintenance_at': computer.next_maintenance_at.strftime('%d.%m.%Y') if computer.next_maintenance_at else '-',
        'fault_count': computer.faults.count(),
        'active_fault': None,
    }
    if active_fault:
        payload['active_fault'] = {
            'id': active_fault.id,
            'description': active_fault.description,
            'category': active_fault.category,
            'category_display': active_fault.get_category_display(),
            'priority': active_fault.priority,
            'priority_display': active_fault.get_priority_display(),
            'status': active_fault.status,
            'status_display': active_fault.get_status_display(),
            'assigned_to': active_fault.assigned_to.username if active_fault.assigned_to else '-',
            'created_at': timezone.localtime(active_fault.created_at).strftime('%d.%m.%Y %H:%M'),
        }
    return payload


def _dashboard_stats():
    labs = Laboratory.objects.all()
    total_labs = labs.count()
    total_computers = Computer.objects.count()
    ok_computers = Computer.objects.filter(status=ComputerStatus.OK).count()
    faulty_computers = Computer.objects.filter(status=ComputerStatus.FAULTY).count()
    maintenance_computers = Computer.objects.filter(status=ComputerStatus.MAINTENANCE).count()
    active_faults = FaultReport.objects.filter(status__in=OPEN_STATUSES).count()
    resolved_faults = FaultReport.objects.filter(status=FaultStatus.RESOLVED).count()
    urgent_faults = FaultReport.objects.filter(status__in=OPEN_STATUSES, priority=FaultPriority.URGENT).count()
    my_assigned_faults = 0

    most_faulty_lab = '-'
    max_count = 0
    for lab in labs:
        fault_count = FaultReport.objects.filter(computer__laboratory=lab).count()
        if fault_count > max_count:
            max_count = fault_count
            most_faulty_lab = lab.name

    return {
        'total_labs': total_labs,
        'total_computers': total_computers,
        'ok_computers': ok_computers,
        'faulty_computers': faulty_computers,
        'maintenance_computers': maintenance_computers,
        'active_faults': active_faults,
        'resolved_faults': resolved_faults,
        'urgent_faults': urgent_faults,
        'my_assigned_faults': my_assigned_faults,
        'most_faulty_lab': most_faulty_lab,
    }


def _technicians():
    return User.objects.filter(profile__role__in=[UserRole.ADMIN, UserRole.TECHNICIAN], is_active=True).select_related('profile').order_by('username')


@login_required
def dashboard_view(request):
    role = get_role(request.user)
    stats = _dashboard_stats()
    stats['my_assigned_faults'] = FaultReport.objects.filter(status__in=OPEN_STATUSES, assigned_to=request.user).count()
    context = {
        'labs': Laboratory.objects.all(),
        'stats': stats,
        'role': role,
        'active_faults': FaultReport.objects.select_related('computer', 'computer__laboratory').filter(status__in=OPEN_STATUSES)[:12],
        'categories': FaultCategory.choices,
        'priorities': FaultPriority.choices,
        'fault_statuses': FaultStatus.choices,
        'technicians': _technicians(),
    }
    return render(request, 'dashboard.html', context)


@role_required(UserRole.ADMIN)
def admin_panel_view(request):
    if request.method == 'POST':
        action = request.POST.get('action')
        try:
            if action == 'create_lab':
                Laboratory.objects.create(
                    name=request.POST.get('name', '').strip(),
                    floor=request.POST.get('floor', '').strip(),
                    description=request.POST.get('description', '').strip(),
                )
                messages.success(request, 'Laboratuvar eklendi.')

            elif action == 'delete_lab':
                lab = get_object_or_404(Laboratory, id=request.POST.get('lab_id'))
                lab.delete()
                messages.success(request, 'Laboratuvar silindi.')

            elif action == 'update_lab':
                lab = get_object_or_404(Laboratory, id=request.POST.get('lab_id'))
                lab.name = request.POST.get('name', '').strip() or lab.name
                lab.floor = request.POST.get('floor', '').strip()
                lab.description = request.POST.get('description', '').strip()
                lab.save()
                messages.success(request, 'Laboratuvar güncellendi.')

            elif action == 'create_computer':
                lab = get_object_or_404(Laboratory, id=request.POST.get('lab_id'))
                Computer.objects.create(
                    laboratory=lab,
                    code=request.POST.get('code', '').strip(),
                    position_x=int(request.POST.get('position_x') or 100),
                    position_y=int(request.POST.get('position_y') or 100),
                    row_no=int(request.POST.get('row_no') or 1),
                    column_no=int(request.POST.get('column_no') or 1),
                    serial_number=request.POST.get('serial_number', '').strip(),
                    location_note=request.POST.get('location_note', '').strip(),
                )
                messages.success(request, 'Bilgisayar eklendi.')

            elif action == 'delete_computer':
                computer = get_object_or_404(Computer, id=request.POST.get('computer_id'))
                computer.delete()
                messages.success(request, 'Bilgisayar silindi.')

            elif action == 'reset_computer':
                computer = get_object_or_404(Computer, id=request.POST.get('computer_id'))
                computer.status = ComputerStatus.OK
                computer.last_checked_at = timezone.now()
                computer.save()
                FaultReport.objects.filter(computer=computer, status__in=OPEN_STATUSES).update(
                    status=FaultStatus.RESOLVED,
                    resolved_by=request.user,
                    resolved_at=timezone.now(),
                    technician_note='Admin tarafından durum sıfırlandı.'
                )
                messages.success(request, 'PC durumu sıfırlandı.')

            elif action == 'create_user':
                username = request.POST.get('username', '').strip()
                password = request.POST.get('password', '').strip()
                role = request.POST.get('role')
                full_name = request.POST.get('full_name', '').strip()
                if not username or not password or role not in UserRole.values:
                    raise ValueError('Kullanıcı adı, şifre ve rol zorunludur.')
                user = User.objects.create_user(username=username, password=password)
                if full_name:
                    parts = full_name.split(' ', 1)
                    user.first_name = parts[0]
                    if len(parts) > 1:
                        user.last_name = parts[1]
                    user.save()
                user.profile.role = role
                user.profile.save()
                messages.success(request, 'Kullanıcı oluşturuldu.')

            elif action == 'update_user_role':
                user = get_object_or_404(User, id=request.POST.get('user_id'))
                role = request.POST.get('role')
                if role in UserRole.values:
                    user.profile.role = role
                    user.profile.save()
                    messages.success(request, 'Kullanıcı rolü güncellendi.')

            elif action == 'reset_user_password':
                user = get_object_or_404(User, id=request.POST.get('user_id'))
                password = request.POST.get('password', '').strip()
                if len(password) < 6:
                    raise ValueError('Şifre en az 6 karakter olmalı.')
                user.set_password(password)
                user.save()
                messages.success(request, 'Kullanıcı şifresi sıfırlandı.')

            elif action == 'toggle_user':
                user = get_object_or_404(User, id=request.POST.get('user_id'))
                if user.username == 'admin':
                    messages.error(request, 'Varsayılan admin kullanıcısı pasifleştirilemez.')
                else:
                    user.is_active = not user.is_active
                    user.save()
                    messages.success(request, 'Kullanıcı durumu güncellendi.')
        except Exception as exc:
            messages.error(request, f'İşlem başarısız: {exc}')
        return redirect('admin_panel')

    context = {
        'labs': Laboratory.objects.all(),
        'computers': Computer.objects.select_related('laboratory').all(),
        'users': User.objects.select_related('profile').all().order_by('id'),
        'roles': UserRole.choices,
        'backup_files': sorted((settings.BASE_DIR / 'backups').glob('*.sqlite3'), reverse=True)[:10] if (settings.BASE_DIR / 'backups').exists() else [],
    }
    return render(request, 'admin_panel.html', context)


@login_required
@require_GET
def api_labs(request):
    labs = Laboratory.objects.all()
    stats = _dashboard_stats()
    stats['my_assigned_faults'] = FaultReport.objects.filter(status__in=OPEN_STATUSES, assigned_to=request.user).count()
    return JsonResponse({
        'ok': True,
        'labs': [{'id': lab.id, 'name': lab.name, 'floor': lab.floor} for lab in labs],
        'stats': stats,
    })


@login_required
@require_GET
def api_lab_computers(request, lab_id):
    lab = get_object_or_404(Laboratory, id=lab_id)
    computers = lab.computers.all()
    return JsonResponse({'ok': True, 'lab': {'id': lab.id, 'name': lab.name}, 'computers': [_computer_payload(c) for c in computers]})


@login_required
@require_POST
def api_update_computer_status(request, computer_id):
    role = get_role(request.user)
    computer = get_object_or_404(Computer, id=computer_id)

    try:
        payload = json.loads(request.body.decode('utf-8'))
    except json.JSONDecodeError:
        return _json_error('Geçersiz JSON verisi.')

    new_status = payload.get('status')
    description = (payload.get('description') or '').strip()
    category = payload.get('category') or FaultCategory.OTHER
    priority = payload.get('priority') or FaultPriority.MEDIUM
    assigned_to_id = payload.get('assigned_to')

    if new_status not in ComputerStatus.values:
        return _json_error('Geçersiz bilgisayar durumu.')

    if role == UserRole.TEACHER and new_status != ComputerStatus.FAULTY:
        return _json_error('Öğretmen sadece arıza bildirimi yapabilir.', status=403)

    if new_status == ComputerStatus.MAINTENANCE and role not in [UserRole.ADMIN, UserRole.TECHNICIAN]:
        return _json_error('Bakım durumuna sadece Admin veya Tekniker alabilir.', status=403)

    if new_status == ComputerStatus.OK and role not in [UserRole.ADMIN, UserRole.TECHNICIAN]:
        return _json_error('Sorunu yalnızca Admin veya Tekniker çözüldü durumuna alabilir.', status=403)

    if new_status == ComputerStatus.FAULTY and not description:
        return _json_error('Arızalı durum için açıklama zorunludur.')

    assigned_user = None
    if assigned_to_id and role in [UserRole.ADMIN, UserRole.TECHNICIAN]:
        assigned_user = User.objects.filter(id=assigned_to_id, is_active=True).first()

    computer.last_checked_at = timezone.now()
    changed_fault = None

    if new_status == ComputerStatus.FAULTY:
        changed_fault = (
            FaultReport.objects
            .filter(computer=computer, status__in=OPEN_STATUSES)
            .order_by('-created_at')
            .first()
        )

        if changed_fault:
            changed_fault.description = description
            changed_fault.category = category if category in FaultCategory.values else FaultCategory.OTHER
            changed_fault.priority = priority if priority in FaultPriority.values else FaultPriority.MEDIUM
            changed_fault.status = FaultStatus.ACTIVE
            if assigned_user:
                changed_fault.assigned_to = assigned_user
            changed_fault.reported_by = changed_fault.reported_by or request.user
            changed_fault.resolved_by = None
            changed_fault.resolved_at = None
            changed_fault.save()
        else:
            changed_fault = FaultReport.objects.create(
                computer=computer,
                reported_by=request.user,
                assigned_to=assigned_user,
                description=description,
                category=category if category in FaultCategory.values else FaultCategory.OTHER,
                priority=priority if priority in FaultPriority.values else FaultPriority.MEDIUM,
                status=FaultStatus.ACTIVE,
            )
            technicians = User.objects.filter(profile__role__in=[UserRole.ADMIN, UserRole.TECHNICIAN], is_active=True)
            for recipient in technicians:
                Notification.objects.create(
                    recipient=recipient,
                    title=f'Yeni arıza: {computer.code}',
                    message=f'{computer.code} için arıza bildirildi: {description[:140]}'
                )

        computer.status = ComputerStatus.FAULTY

    elif new_status == ComputerStatus.OK:
        now = timezone.now()
        for fault in FaultReport.objects.filter(computer=computer, status__in=OPEN_STATUSES):
            fault.status = FaultStatus.RESOLVED
            fault.resolved_by = request.user
            fault.resolved_at = now
            if not fault.technician_note:
                fault.technician_note = 'Bilgisayar durumu sorunsuz olarak güncellendi.'
            fault.save()
        computer.status = ComputerStatus.OK

    else:
        computer.status = ComputerStatus.MAINTENANCE
        computer.last_maintenance_at = date.today()

    computer.save()

    return JsonResponse({
        'ok': True,
        'computer': _computer_payload(computer),
        'fault_id': changed_fault.id if changed_fault else None,
        'stats': _dashboard_stats(),
    })


@login_required
@require_POST
def api_save_computer_positions(request):
    role = get_role(request.user)
    if role != UserRole.ADMIN:
        return _json_error('Harita düzenleme için Admin yetkisi gerekir.', status=403)
    try:
        payload = json.loads(request.body.decode('utf-8'))
    except json.JSONDecodeError:
        return _json_error('Geçersiz JSON verisi.')
    positions = payload.get('positions', [])
    updated = 0
    for item in positions:
        try:
            computer = Computer.objects.get(id=int(item['id']))
            computer.position_x = max(30, int(item['x']))
            computer.position_y = max(30, int(item['y']))
            computer.save(update_fields=['position_x', 'position_y'])
            updated += 1
        except Exception:
            continue
    return JsonResponse({'ok': True, 'updated': updated})


@role_required(UserRole.ADMIN)
def backup_database_view(request):
    backup_dir = settings.BASE_DIR / 'backups'
    backup_dir.mkdir(exist_ok=True)
    source = settings.BASE_DIR / 'lab_control_django.db'
    stamp = timezone.localtime().strftime('%Y%m%d_%H%M%S')
    target = backup_dir / f'lab_control_backup_{stamp}.sqlite3'
    if not source.exists():
        messages.error(request, 'Veritabanı dosyası bulunamadı.')
        return redirect('admin_panel')
    shutil.copy2(source, target)
    messages.success(request, f'Yedek alındı: {target.name}')
    return redirect('admin_panel')


@role_required(UserRole.ADMIN)
def download_backup_view(request, filename):
    backup_path = (settings.BASE_DIR / 'backups' / filename).resolve()
    backup_root = (settings.BASE_DIR / 'backups').resolve()
    if backup_root not in backup_path.parents and backup_path != backup_root:
        return _json_error('Geçersiz dosya yolu.', status=400)
    if not backup_path.exists():
        return _json_error('Yedek dosyası bulunamadı.', status=404)
    return FileResponse(open(backup_path, 'rb'), as_attachment=True, filename=backup_path.name)
