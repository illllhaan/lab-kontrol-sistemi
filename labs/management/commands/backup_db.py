import shutil
from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone


class Command(BaseCommand):
    help = 'SQLite veritabanını backups klasörüne yedekler.'

    def add_arguments(self, parser):
        parser.add_argument('--silent', action='store_true')

    def handle(self, *args, **options):
        db_path = settings.BASE_DIR / 'lab_control_django.db'
        backup_dir = settings.BASE_DIR / 'backups'
        backup_dir.mkdir(exist_ok=True)
        if not db_path.exists():
            if not options['silent']:
                self.stdout.write(self.style.WARNING('Veritabanı dosyası henüz yok.'))
            return
        stamp = timezone.localtime().strftime('%Y%m%d_%H%M%S')
        target = backup_dir / f'lab_control_backup_{stamp}.sqlite3'
        shutil.copy2(db_path, target)
        if not options['silent']:
            self.stdout.write(self.style.SUCCESS(f'Yedek alındı: {target.name}'))
