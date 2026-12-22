from django.conf import settings
from django.db import models
from labs.models import Computer


class FaultCategory(models.TextChoices):
    INTERNET = 'INTERNET', 'İnternet / Ağ'
    KEYBOARD = 'KEYBOARD', 'Klavye'
    MOUSE = 'MOUSE', 'Mouse'
    MONITOR = 'MONITOR', 'Monitör'
    SOFTWARE = 'SOFTWARE', 'Yazılım'
    HARDWARE = 'HARDWARE', 'Donanım'
    ELECTRIC = 'ELECTRIC', 'Elektrik'
    PROJECTOR = 'PROJECTOR', 'Projeksiyon / Ekran'
    AUDIO = 'AUDIO', 'Ses / Kulaklık'
    OTHER = 'OTHER', 'Diğer'


class FaultPriority(models.TextChoices):
    LOW = 'LOW', 'Düşük'
    MEDIUM = 'MEDIUM', 'Orta'
    HIGH = 'HIGH', 'Yüksek'
    URGENT = 'URGENT', 'Acil'


class FaultStatus(models.TextChoices):
    ACTIVE = 'ACTIVE', 'Yeni Bildirim'
    IN_PROGRESS = 'IN_PROGRESS', 'İşleme Alındı'
    WAITING_PART = 'WAITING_PART', 'Parça Bekleniyor'
    RESOLVED = 'RESOLVED', 'Çözüldü'
    CANCELLED = 'CANCELLED', 'İptal Edildi'


class FaultReport(models.Model):
    computer = models.ForeignKey(Computer, on_delete=models.CASCADE, related_name='faults')
    reported_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='reported_faults')
    resolved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='resolved_faults')
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='assigned_faults')
    description = models.TextField()
    technician_note = models.TextField(blank=True)
    category = models.CharField(max_length=30, choices=FaultCategory.choices, default=FaultCategory.OTHER)
    priority = models.CharField(max_length=30, choices=FaultPriority.choices, default=FaultPriority.MEDIUM)
    status = models.CharField(max_length=30, choices=FaultStatus.choices, default=FaultStatus.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Arıza Kaydı'
        verbose_name_plural = 'Arıza Kayıtları'

    def __str__(self):
        return f'{self.computer.code} - {self.get_status_display()}'

    @property
    def is_open(self):
        return self.status not in [FaultStatus.RESOLVED, FaultStatus.CANCELLED]
