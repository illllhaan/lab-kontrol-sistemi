from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('labs', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='computer',
            name='last_maintenance_at',
            field=models.DateField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='computer',
            name='next_maintenance_at',
            field=models.DateField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='computer',
            name='serial_number',
            field=models.CharField(blank=True, max_length=120),
        ),
        migrations.AddField(
            model_name='computer',
            name='location_note',
            field=models.CharField(blank=True, max_length=180),
        ),
    ]
