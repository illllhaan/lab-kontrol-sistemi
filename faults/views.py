from io import BytesIO
import json
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from accounts.models import UserRole
from accounts.utils import get_role
from labs.models import Computer, ComputerStatus, Laboratory
from notifications.models import Notification
from .models import FaultReport, FaultStatus, FaultCategory, FaultPriority

User = get_user_model()
OPEN_STATUSES = [FaultStatus.ACTIVE, FaultStatus.IN_PROGRESS, FaultStatus.WAITING_PART]


def _json_error(message, status=400):
    return JsonResponse({'ok': False, 'detail': message}, status=status)


def _fault_payload(fault):
    return {
        'id': fault.id,
        'computer_id': fault.computer_id,
        'computer_code': fault.computer.code,
        'laboratory_id': fault.computer.laboratory_id,
        'laboratory': fault.computer.laboratory.name,
        'description': fault.description,
        'technician_note': fault.technician_note,
        'category': fault.category,
        'category_display': fault.get_category_display(),
        'priority': fault.priority,
        'priority_display': fault.get_priority_display(),
        'status': fault.status,
        'status_display': fault.get_status_display(),
        'reported_by': fault.reported_by.username if fault.reported_by else '-',
        'resolved_by': fault.resolved_by.username if fault.resolved_by else '-',
        'assigned_to_id': fault.assigned_to_id,
        'assigned_to': fault.assigned_to.username if fault.assigned_to else '-',
        'created_at': timezone.localtime(fault.created_at).strftime('%d.%m.%Y %H:%M'),
        'updated_at': timezone.localtime(fault.updated_at).strftime('%d.%m.%Y %H:%M'),
        'resolved_at': timezone.localtime(fault.resolved_at).strftime('%d.%m.%Y %H:%M') if fault.resolved_at else '-',
        'is_open': fault.status in OPEN_STATUSES,
    }


def _apply_fault_filters(request, queryset):
    status = request.GET.get('status')
    lab_id = request.GET.get('lab_id')
    category = request.GET.get('category')
    priority = request.GET.get('priority')
    assigned_to = request.GET.get('assigned_to')
    query = request.GET.get('q', '').strip()
    date_from = request.GET.get('date_from', '').strip()
    date_to = request.GET.get('date_to', '').strip()

    if status == 'OPEN':
        queryset = queryset.filter(status__in=OPEN_STATUSES)
    elif status:
        queryset = queryset.filter(status=status)
    if lab_id:
        queryset = queryset.filter(computer__laboratory_id=lab_id)
    if category:
        queryset = queryset.filter(category=category)
    if priority:
        queryset = queryset.filter(priority=priority)
    if assigned_to == 'ME' and request.user.is_authenticated:
        queryset = queryset.filter(assigned_to=request.user)
    elif assigned_to:
        queryset = queryset.filter(assigned_to_id=assigned_to)
    if query:
        queryset = queryset.filter(
            Q(computer__code__icontains=query) |
            Q(description__icontains=query) |
            Q(technician_note__icontains=query) |
            Q(computer__laboratory__name__icontains=query)
        )
    if date_from:
        queryset = queryset.filter(created_at__date__gte=date_from)
    if date_to:
        queryset = queryset.filter(created_at__date__lte=date_to)
    return queryset


@login_required
@require_GET
def api_faults(request):
    faults = FaultReport.objects.select_related('computer', 'computer__laboratory', 'reported_by', 'resolved_by', 'assigned_to').all()
    faults = _apply_fault_filters(request, faults)
    return JsonResponse({'ok': True, 'faults': [_fault_payload(f) for f in faults[:300]]})


@login_required
@require_GET
def api_computer_history(request, computer_id):
    computer = get_object_or_404(Computer, id=computer_id)
    faults = computer.faults.select_related('reported_by', 'resolved_by', 'assigned_to').all()
    return JsonResponse({'ok': True, 'history': [_fault_payload(f) for f in faults]})


@login_required
@require_POST
def api_resolve_fault(request, fault_id):
    return api_update_fault(request, fault_id)


@login_required
@require_POST
def api_update_fault(request, fault_id):
    role = get_role(request.user)
    if role not in [UserRole.ADMIN, UserRole.TECHNICIAN]:
        return _json_error('Bu işlem için Admin veya Tekniker yetkisi gerekir.', status=403)

    fault = get_object_or_404(FaultReport.objects.select_related('computer'), id=fault_id)
    try:
        payload = json.loads(request.body.decode('utf-8'))
    except json.JSONDecodeError:
        return _json_error('Geçersiz JSON verisi.')

    note = (payload.get('technician_note') or '').strip()
    new_status = payload.get('status') or fault.status
    category = payload.get('category') or fault.category
    priority = payload.get('priority') or fault.priority
    assigned_to_id = payload.get('assigned_to')

    if new_status not in FaultStatus.values:
        return _json_error('Geçersiz arıza durumu.')
    if category not in FaultCategory.values:
        category = fault.category
    if priority not in FaultPriority.values:
        priority = fault.priority

    if assigned_to_id:
        assigned_user = User.objects.filter(id=assigned_to_id, is_active=True).first()
        fault.assigned_to = assigned_user
    elif payload.get('assigned_to') == '':
        fault.assigned_to = None

    fault.category = category
    fault.priority = priority

    if new_status == FaultStatus.RESOLVED:
        if not note and not fault.technician_note:
            return _json_error('Çözüm notu zorunludur.')
        now = timezone.now()
        open_faults = FaultReport.objects.filter(computer=fault.computer, status__in=OPEN_STATUSES)
        for item in open_faults:
            item.status = FaultStatus.RESOLVED
            item.technician_note = note or item.technician_note
            item.resolved_by = request.user
            item.resolved_at = now
            item.save()
        fault.refresh_from_db()
        fault.computer.status = ComputerStatus.OK
        fault.computer.last_checked_at = now
        fault.computer.save()
    elif new_status == FaultStatus.CANCELLED:
        fault.status = FaultStatus.CANCELLED
        fault.technician_note = note or fault.technician_note or 'Arıza kaydı iptal edildi.'
        fault.resolved_by = request.user
        fault.resolved_at = timezone.now()
        fault.save()
        if not FaultReport.objects.filter(computer=fault.computer, status__in=OPEN_STATUSES).exists():
            fault.computer.status = ComputerStatus.OK
            fault.computer.save()
    else:
        fault.status = new_status
        if note:
            fault.technician_note = note
        fault.save()
        if new_status in OPEN_STATUSES:
            fault.computer.status = ComputerStatus.FAULTY
            fault.computer.save()

    if fault.assigned_to and fault.assigned_to != request.user and new_status in OPEN_STATUSES:
        Notification.objects.create(
            recipient=fault.assigned_to,
            title=f'Görev atandı: {fault.computer.code}',
            message=f'{fault.computer.code} arızası size atandı. Durum: {fault.get_status_display()}'
        )

    return JsonResponse({'ok': True, 'fault': _fault_payload(fault)})


@login_required
@require_GET
def api_unread_notifications(request):
    notifications = request.user.notifications.filter(is_read=False)[:20]
    return JsonResponse({
        'ok': True,
        'count': request.user.notifications.filter(is_read=False).count(),
        'notifications': [
            {
                'id': n.id,
                'title': n.title,
                'message': n.message,
                'created_at': timezone.localtime(n.created_at).strftime('%d.%m.%Y %H:%M')
            } for n in notifications
        ]
    })


@login_required
@require_POST
def api_mark_notifications_read(request):
    request.user.notifications.filter(is_read=False).update(is_read=True)
    return JsonResponse({'ok': True})


def _style_ws(ws):
    header_fill = PatternFill('solid', fgColor='1E3A8A')
    header_font = Font(color='FFFFFF', bold=True)
    thin = Side(style='thin', color='D9E2EC')
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal='center')
        cell.border = border
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.border = border
            cell.alignment = Alignment(vertical='top', wrap_text=True)
    ws.freeze_panes = 'A2'
    ws.auto_filter.ref = ws.dimensions
    for col in ws.columns:
        max_len = 10
        letter = get_column_letter(col[0].column)
        for cell in col:
            value = '' if cell.value is None else str(cell.value)
            max_len = max(max_len, min(len(value), 50))
        ws.column_dimensions[letter].width = max_len + 2


@login_required
def export_faults_xlsx(request):
    role = get_role(request.user)
    if role not in [UserRole.ADMIN, UserRole.TECHNICIAN]:
        return HttpResponse('Bu raporu indirme yetkin yok.', status=403)

    # Excel raporu artık varsayılan olarak TÜM arıza kayıtlarını getirir.
    # Önceki sürümde sağ paneldeki filtreler rapora da uygulanabildiği için
    # "Bana atananlar" gibi bir filtre açıkken rapor boş görünebiliyordu.
    # Filtreli rapor gerekirse URL'ye ?filtered=1 eklenebilir.
    all_faults = FaultReport.objects.select_related(
        'computer', 'computer__laboratory', 'reported_by', 'resolved_by', 'assigned_to'
    ).all()
    faults = _apply_fault_filters(request, all_faults) if request.GET.get('filtered') == '1' else all_faults

    wb = Workbook()
    ws = wb.active
    ws.title = 'Tüm Arızalar'

    headers = [
        'ID', 'Laboratuvar', 'Bilgisayar', 'Kategori', 'Öncelik', 'Durum', 'Atanan',
        'Açıklama', 'Bildiren', 'Çözen', 'Tekniker Notu', 'Oluşturulma', 'Güncelleme', 'Çözülme'
    ]
    ws.append(headers)

    for fault in faults:
        ws.append([
            fault.id,
            fault.computer.laboratory.name,
            fault.computer.code,
            fault.get_category_display(),
            fault.get_priority_display(),
            fault.get_status_display(),
            fault.assigned_to.username if fault.assigned_to else '-',
            fault.description,
            fault.reported_by.username if fault.reported_by else '-',
            fault.resolved_by.username if fault.resolved_by else '-',
            fault.technician_note,
            timezone.localtime(fault.created_at).strftime('%d.%m.%Y %H:%M'),
            timezone.localtime(fault.updated_at).strftime('%d.%m.%Y %H:%M'),
            timezone.localtime(fault.resolved_at).strftime('%d.%m.%Y %H:%M') if fault.resolved_at else '-',
        ])

    # Eski bir bug yüzünden PC kırmızı/bakımda kalmış ama arıza kaydı oluşmamışsa,
    # raporda tamamen kaybolmasın diye bu PC'leri de uyarı satırı olarak ekliyoruz.
    faulty_or_maintenance = Computer.objects.select_related('laboratory').filter(
        status__in=[ComputerStatus.FAULTY, ComputerStatus.MAINTENANCE]
    )
    fault_computer_ids = set(faults.values_list('computer_id', flat=True))
    for computer in faulty_or_maintenance.exclude(id__in=fault_computer_ids):
        ws.append([
            f'PC-{computer.id}',
            computer.laboratory.name,
            computer.code,
            'Sistem Durumu',
            '-',
            computer.get_status_display(),
            '-',
            'Bu bilgisayarın durumu arızalı/bakımda görünüyor ancak arıza kayıt tablosunda detay bulunamadı.',
            '-',
            '-',
            '-',
            timezone.localtime(computer.last_checked_at).strftime('%d.%m.%Y %H:%M') if computer.last_checked_at else '-',
            '-',
            '-',
        ])
    _style_ws(ws)

    open_ws = wb.create_sheet('Açık Arızalar')
    open_ws.append(headers)
    open_faults = faults.filter(status__in=OPEN_STATUSES)
    for fault in open_faults:
        open_ws.append([
            fault.id,
            fault.computer.laboratory.name,
            fault.computer.code,
            fault.get_category_display(),
            fault.get_priority_display(),
            fault.get_status_display(),
            fault.assigned_to.username if fault.assigned_to else '-',
            fault.description,
            fault.reported_by.username if fault.reported_by else '-',
            fault.resolved_by.username if fault.resolved_by else '-',
            fault.technician_note,
            timezone.localtime(fault.created_at).strftime('%d.%m.%Y %H:%M'),
            timezone.localtime(fault.updated_at).strftime('%d.%m.%Y %H:%M'),
            timezone.localtime(fault.resolved_at).strftime('%d.%m.%Y %H:%M') if fault.resolved_at else '-',
        ])
    _style_ws(open_ws)

    pc_ws = wb.create_sheet('PC Durumları')
    pc_ws.append(['Laboratuvar', 'Bilgisayar', 'Durum', 'Son Kontrol', 'Toplam Arıza', 'Açık Arıza', 'Son Açıklama'])
    for computer in Computer.objects.select_related('laboratory').prefetch_related('faults').order_by('laboratory__id', 'code'):
        active_fault = computer.faults.filter(status__in=OPEN_STATUSES).order_by('-created_at').first()
        last_fault = computer.faults.order_by('-created_at').first()
        pc_ws.append([
            computer.laboratory.name,
            computer.code,
            computer.get_status_display(),
            timezone.localtime(computer.last_checked_at).strftime('%d.%m.%Y %H:%M') if computer.last_checked_at else '-',
            computer.faults.count(),
            'Var' if active_fault else 'Yok',
            (active_fault.description if active_fault else (last_fault.description if last_fault else '-')),
        ])
    _style_ws(pc_ws)

    summary = wb.create_sheet('Özet')
    summary.append(['Metrik', 'Değer'])
    summary.append(['Toplam arıza kaydı', faults.count()])
    summary.append(['Açık arıza', faults.filter(status__in=OPEN_STATUSES).count()])
    summary.append(['Çözülen arıza', faults.filter(status=FaultStatus.RESOLVED).count()])
    summary.append(['İptal edilen arıza', faults.filter(status=FaultStatus.CANCELLED).count()])
    summary.append(['Acil açık arıza', faults.filter(priority=FaultPriority.URGENT, status__in=OPEN_STATUSES).count()])
    summary.append(['Arızalı PC sayısı', Computer.objects.filter(status=ComputerStatus.FAULTY).count()])
    summary.append(['Bakımda PC sayısı', Computer.objects.filter(status=ComputerStatus.MAINTENANCE).count()])
    summary.append(['Rapor kapsamı', 'Tüm kayıtlar' if request.GET.get('filtered') != '1' else 'Filtreli kayıtlar'])
    summary.append(['Rapor tarihi', timezone.localtime().strftime('%d.%m.%Y %H:%M')])
    _style_ws(summary)

    by_lab = wb.create_sheet('Lab Özet')
    by_lab.append(['Laboratuvar', 'Toplam Arıza', 'Açık Arıza', 'Arızalı PC', 'Bakımda PC'])
    for lab in Laboratory.objects.all():
        by_lab.append([
            lab.name,
            faults.filter(computer__laboratory=lab).count(),
            faults.filter(computer__laboratory=lab, status__in=OPEN_STATUSES).count(),
            Computer.objects.filter(laboratory=lab, status=ComputerStatus.FAULTY).count(),
            Computer.objects.filter(laboratory=lab, status=ComputerStatus.MAINTENANCE).count(),
        ])
    _style_ws(by_lab)

    by_category = wb.create_sheet('Kategori Özet')
    by_category.append(['Kategori', 'Adet'])
    for item in faults.values('category').annotate(total=Count('id')).order_by('-total'):
        display = dict(FaultCategory.choices).get(item['category'], item['category'])
        by_category.append([display, item['total']])
    _style_ws(by_category)

    output = BytesIO()
    wb.save(output)
    output.seek(0)
    filename = f'ariza_raporu_{timezone.localtime().strftime("%Y%m%d_%H%M")}.xlsx'
    response = HttpResponse(output.getvalue(), content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = f"attachment; filename=\"{filename}\"; filename*=UTF-8''{filename}"
    response['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
    return response


@login_required
def printable_fault_report(request):
    role = get_role(request.user)
    if role not in [UserRole.ADMIN, UserRole.TECHNICIAN]:
        return HttpResponse('Bu raporu görüntüleme yetkin yok.', status=403)
    faults = FaultReport.objects.select_related('computer', 'computer__laboratory', 'reported_by', 'resolved_by', 'assigned_to').all()
    faults = _apply_fault_filters(request, faults)
    context = {
        'faults': faults,
        'generated_at': timezone.localtime(),
        'open_count': faults.filter(status__in=OPEN_STATUSES).count(),
        'resolved_count': faults.filter(status=FaultStatus.RESOLVED).count(),
        'urgent_count': faults.filter(priority=FaultPriority.URGENT, status__in=OPEN_STATUSES).count(),
    }
    return render(request, 'printable_report.html', context)
