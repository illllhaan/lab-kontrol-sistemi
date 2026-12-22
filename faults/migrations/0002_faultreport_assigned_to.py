from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('faults', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='faultreport',
            name='assigned_to',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='assigned_faults', to=settings.AUTH_USER_MODEL),
        ),
        migrations.AlterField(
            model_name='faultreport',
            name='status',
            field=models.CharField(choices=[('ACTIVE', 'Yeni Bildirim'), ('IN_PROGRESS', 'İşleme Alındı'), ('WAITING_PART', 'Parça Bekleniyor'), ('RESOLVED', 'Çözüldü'), ('CANCELLED', 'İptal Edildi')], default='ACTIVE', max_length=30),
        ),
        migrations.AlterField(
            model_name='faultreport',
            name='category',
            field=models.CharField(choices=[('INTERNET', 'İnternet / Ağ'), ('KEYBOARD', 'Klavye'), ('MOUSE', 'Mouse'), ('MONITOR', 'Monitör'), ('SOFTWARE', 'Yazılım'), ('HARDWARE', 'Donanım'), ('ELECTRIC', 'Elektrik'), ('PROJECTOR', 'Projeksiyon / Ekran'), ('AUDIO', 'Ses / Kulaklık'), ('OTHER', 'Diğer')], default='OTHER', max_length=30),
        ),
    ]
