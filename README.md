# Database Jurnal Indonesia (MVP)

Aplikasi web untuk mengelola & mencari database jurnal ilmiah Indonesia.
Area publik untuk pencarian (tanpa login) + panel admin untuk CRUD jurnal.

Tech: **FastAPI · SQLAlchemy (SQLite) · Jinja2 · session-based auth**.

## Menjalankan (development)

```bash
# 1. Buat virtualenv & install dependency
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 2. Buat akun admin pertama
python seed_admin.py admin rahasia123 admin@example.com

# 3. Jalankan server
uvicorn app.main:app --reload
```

Buka:
- Publik (pencarian): http://127.0.0.1:8000/
- Admin: http://127.0.0.1:8000/admin/login

## Struktur

- `app/models.py` — tabel `journals`, `admins`, `users` (users disiapkan untuk Fase 2)
- `app/routers/public.py` — `/`, `/journals/{id}`, `/api/search`
- `app/routers/admin.py` — `/admin/*` + API CRUD `/api/journals`
- `app/utils/upload.py` — simpan & validasi cover (jpg/png/webp, maks 2 MB)
- Cover disimpan di `app/static/uploads/covers/`, DB hanya menyimpan nama file.

## Konfigurasi (`.env`)

- `SECRET_KEY` — kunci session cookie (wajib diganti di produksi)
- `DATABASE_URL` — default `sqlite:///./jurnal.db` (bisa diganti ke PostgreSQL)
