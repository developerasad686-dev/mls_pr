# MLS / Bell-LaPadula demo (Django) — login + admin tasdiqlash

    python -m venv .venv
    source .venv/bin/activate      # Windows: .venv\Scripts\activate
    pip install django
    python manage.py makemigrations core
    python manage.py migrate
    python manage.py seed_data
    python manage.py runserver

`python manage.py seed_data` demo foydalanuvchilar va namunaviy ma'lumotlarni yaratadi.

## Foydalanuvchilarni boshqarish
- `/manage/` — arizalarni tasdiqlash, **yangi foydalanuvchi yaratish**, **parolni tiklash**, **o'chirish**
- `/admin/` — standart Django admin (faqat `is_staff`)
