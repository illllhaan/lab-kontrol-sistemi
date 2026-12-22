from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from accounts.models import UserRole
from labs.models import Computer, ComputerStatus, Laboratory
from faults.models import FaultReport, FaultStatus

User = get_user_model()


class Command(BaseCommand):
    help = 'Başlangıç kullanıcıları, laboratuvarlar ve bilgisayarları oluşturur.'

    def handle(self, *args, **options):
        with transaction.atomic():
            users = [
                ('admin', 'admin123', 'Sistem', 'Yöneticisi', UserRole.ADMIN, True, True),
                ('tekniker', 'tekniker123', 'Teknik', 'Personel', UserRole.TECHNICIAN, False, False),
                ('ogretmen', 'ogretmen123', 'Öğretmen', 'Kullanıcı', UserRole.TEACHER, False, False),
            ]
            for username, password, first_name, last_name, role, is_staff, is_superuser in users:
                user, created = User.objects.get_or_create(username=username)
                if created:
                    user.set_password(password)
                user.first_name = first_name
                user.last_name = last_name
                user.is_staff = is_staff
                user.is_superuser = is_superuser
                user.is_active = True
                user.save()
                user.profile.role = role
                user.profile.save()

            if Laboratory.objects.count() == 0:
                for lab_index in range(1, 6):
                    lab = Laboratory.objects.create(name=f'Laboratuvar {lab_index}', floor=f'{lab_index}. Kat')
                    pc_number = 1
                    for row in range(1, 6):
                        for col in range(1, 9):
                            Computer.objects.create(
                                laboratory=lab,
                                code=f'LAB{lab_index}-PC{pc_number:02d}',
                                position_x=col * 105,
                                position_y=row * 90,
                                row_no=row,
                                column_no=col,
                            )
                            pc_number += 1

            open_statuses = [FaultStatus.ACTIVE, FaultStatus.IN_PROGRESS, FaultStatus.WAITING_PART]
            for computer in Computer.objects.all():
                open_faults = list(computer.faults.filter(status__in=open_statuses).order_by('-created_at'))
                if open_faults:
                    # Aynı PC için birden fazla açık kayıt varsa en yenisi kalır, eski açık kayıtlar kapatılır.
                    for duplicate in open_faults[1:]:
                        duplicate.status = FaultStatus.CANCELLED
                        if not duplicate.technician_note:
                            duplicate.technician_note = 'Yinelenen açık arıza kaydı otomatik kapatıldı.'
                        duplicate.save()
                    if computer.status == ComputerStatus.OK:
                        computer.status = ComputerStatus.FAULTY
                        computer.save()
                elif computer.status == ComputerStatus.FAULTY:
                    # Açık arıza yoksa PC kırmızı kalmamalı.
                    computer.status = ComputerStatus.OK
                    computer.save()

        self.stdout.write(self.style.SUCCESS('Başlangıç verileri hazır.'))
        self.stdout.write('Veri tutarlılığı kontrol edildi.')
        self.stdout.write('Admin: admin / admin123')
        self.stdout.write('Tekniker: tekniker / tekniker123')
        self.stdout.write('Öğretmen: ogretmen / ogretmen123')
