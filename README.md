# MLS / Bell-LaPadula demo (Django) — login + admin tasdiqlash

    python -m venv .venv
    source .venv/bin/activate      # Windows: .venv\Scripts\activate
    pip install django
    python manage.py makemigrations core
    python manage.py migrate
    python manage.py seed_data
    python manage.py runserver

`python manage.py seed_data` demo foydalanuvchilar va namunaviy ma'lumotlarni yaratadi.

## Render deploy
- GitHub repo uchun Render’da **New > Blueprint** tanlang va `render.yaml`ni ulang.
- Blueprint Free web service va Postgres’ni yaratadi; birinchi build migrations va demo seed’ni ishga tushiradi.
- Bepul web service faol bo‘lmaganda uxlaydi; bepul Postgres 30 kundan keyin tugaydi. Doimiy foydalanish uchun pullik Postgres rejasini tanlang.

## Foydalanuvchilarni boshqarish
- `/manage/` — arizalarni tasdiqlash, **yangi foydalanuvchi yaratish**, **parolni tiklash**, **o'chirish**
- `/admin/` — standart Django admin (faqat `is_staff`)
