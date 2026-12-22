# Laboratuvar Kontrol Sistemi (lab v4)

Okul bilgisayar laboratuvarlarındaki PC'lerin durumunu, arızalarını ve bakımını tek ekrandan takip eden Django web uygulaması.

![Dashboard](docs/dashboard.png)

> Kapadokya Üniversitesi YBS öğrencisi olarak geliştirdiğim bir öğrenci projesidir, üniversitenin resmi yazılımı değildir. Ekran görüntülerindeki veriler örnektir.

## Özellikler

- **2D laboratuvar haritası:** PC'ler duruma göre renklenir, admin konumları sürükle-bırak ile düzenler.
- **Arıza iş akışı:** Yeni Bildirim → İşleme Alındı → Parça Bekleniyor → Çözüldü / İptal. Kategori, öncelik ve tekniker ataması yapılır.
- **Rol bazlı yetki:** Admin, Tekniker ve Öğretmen. Öğretmen yalnızca arıza bildirir.
- **Bildirim merkezi:** Yeni arıza ve görev atamaları uygulama içinde görünür.
- **Raporlama:** 6 sayfalı Excel raporu ve yazdırılabilir (PDF) rapor.
- **Yönetim paneli:** Laboratuvar, bilgisayar, kullanıcı ve veritabanı yedeği yönetimi.

![Bildirim merkezi](docs/bildirimler.png)

## Teknolojiler

Python, Django 5, SQLite, openpyxl, JavaScript, HTML/CSS

## Kurulum

Windows'ta `start_windows.bat` dosyasına çift tıklamak yeterli. Elle kurmak için:

```bash
python -m venv .venv
.venv\Scripts\activate        # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Ardından `http://127.0.0.1:8000/login/` adresini aç. `seed_demo` 5 laboratuvar, 200 bilgisayar ve şu demo hesapları oluşturur:

| Rol | Kullanıcı | Şifre |
|---|---|---|
| Admin | `admin` | `admin123` |
| Tekniker | `tekniker` | `tekniker123` |
| Öğretmen | `ogretmen` | `ogretmen123` |

**Demo hesaplar yalnızca yerel deneme içindir.** Ağda çalıştırmadan önce şifreleri değiştir, `DJANGO_SECRET_KEY` tanımla ve `DJANGO_DEBUG=0` yap.

## Proje yapısı

| Klasör | Görevi |
|---|---|
| `accounts/` | Kullanıcı profili, roller, giriş |
| `labs/` | Laboratuvar, bilgisayar, harita, yönetim paneli |
| `faults/` | Arıza kayıtları, iş akışı, raporlar |
| `notifications/` | Bildirimler |
| `labkontrol/` | Django ayarları ve URL'ler |

## Geliştirici

İlhan Yiğit Kocadere
