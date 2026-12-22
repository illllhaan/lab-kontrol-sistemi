from django.db import models


class ComputerStatus(models.TextChoices):
    OK = 'OK', 'Sorunsuz Çalışıyor'
    FAULTY = 'FAULTY', 'Sorunlu / Arızalı'
    MAINTENANCE = 'MAINTENANCE', 'Bakımda'


class Laboratory(models.Model):
    name = models.CharField(max_length=120)
    floor = models.CharField(max_length=80, blank=True)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['id']
        verbose_name = 'Laboratuvar'
        verbose_name_plural = 'Laboratuvarlar'

    def __str__(self):
        return self.name


class Computer(models.Model):
    laboratory = models.ForeignKey(Laboratory, on_delete=models.CASCADE, related_name='computers')
    code = models.CharField(max_length=60, unique=True)
    status = models.CharField(max_length=20, choices=ComputerStatus.choices, default=ComputerStatus.OK)
    position_x = models.PositiveIntegerField(default=100)
    position_y = models.PositiveIntegerField(default=100)
    row_no = models.PositiveIntegerField(default=1)
    column_no = models.PositiveIntegerField(default=1)
    last_checked_at = models.DateTimeField(null=True, blank=True)
    last_maintenance_at = models.DateField(null=True, blank=True)
    next_maintenance_at = models.DateField(null=True, blank=True)
    serial_number = models.CharField(max_length=120, blank=True)
    location_note = models.CharField(max_length=180, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ['laboratory_id', 'row_no', 'column_no', 'code']
        verbose_name = 'Bilgisayar'
        verbose_name_plural = 'Bilgisayarlar'

    def __str__(self):
        return self.code
