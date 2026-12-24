# SPHOTIK (স্ফটিক) — Django Backend

Production-ready Django 5.x backend for **SPHOTIK (স্ফটিক)** — a member-based Bangla library with a 100% Bangla public UI, English Django Admin, Bangla/Banglish/English fuzzy search, member & donor profile images (`profile_image`), dual-path membership verification, atomic inventory-locked borrowing, and zero-extra-delivery discounted new book purchases.

---

## Quick Local Setup

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py migrate
python manage.py seed_sphotik
python manage.py runserver 127.0.0.1:8000
```

Open:
- **Public Site (100% Bangla):** http://127.0.0.1:8000/
- **Django Admin (English):** http://127.0.0.1:8000/admin/

---

## Demo Accounts (Seeded by `seed_sphotik`)

| Role | Identifier | Password | Notes |
| --- | --- | --- | --- |
| **Admin** | `admin` | `admin1234` | Full Django Admin access (`/admin/`) |
| **Active Member** | `rafiul@sphotik.com` or `০১৭১২-৪৫৮৯২০` | `member1234` | ৳1,500 limit, 5-book cap, 3-year validity |
| **Pending Member** | `tasnim@sphotik.com` or `০১৮১৯-৬৭২৩১০` | `member1234` | Has a pending ৳1,000 Fund application ready to approve in Admin |

---

## Project Architecture

- `config/` — Environment-driven Django settings (`SQLite` dev / `DATABASE_URL` PostgreSQL prod, WhiteNoise static files, Pillow media serving, production security headers).
- `apps/core/` — Bangla template filters (`to_bn`, `format_bdt`, `format_date_bn`, `first_initial`), Pillow image validation & square WebP avatar processor (`images.py`), Bangladesh 64-district & MFS constants, `seed_sphotik` management command, and unified `/rules/` view.
- `apps/accounts/` — Custom `User` (email or Bangla/English BD phone login + `profile_image`), `DeliveryAddress` (max 3 per reader), `/login/`, `/signup/`, `/logout/`, and `/profile/` (with live avatar upload/remove synced to donor leaderboard).
- `apps/library/` — `Category`, `Book`, `SavedBook`, `BookRequest`, Bangla/Banglish phonetic fuzzy search engine (`search.py`), `/`, `/catalog/`, `/books/<slug>/`, `/request/`, `/api/search/`, and `/api/saved/toggle/<id>/`.
- `apps/donations/` — `Donor` (with `profile_image` priority: `donor.profile_image` → `user.profile_image` → Bangla monogram), `DonatedBook`, `/donate/`, and `/api/donors/<id>/books/`.
- `apps/memberships/` — Dual-path `MembershipApplication` (Book Contribution vs. ৳300–৳3,000 Development Fund), `ApplicationBookItem` with photo uploads, `/membership/`, and atomic `approve_application()` that activates 3-year membership and automatically creates/syncs the member's `Donor` leaderboard profile.
- `apps/circulation/` — Persistent DB `Cart`, strict server-side borrowing cap validators (`validators.py`), `/api/cart/...`, `LoanOrder` with `select_for_update()` stock locking (`services.py`), `/checkout/`, `/checkout/success/<order_code>/`, `ReturnPickupRequest`, `LoanRenewalRequest`, and one-click Admin order/renewal lifecycle actions.

---

## Running Tests & Static Collection

```powershell
# Full automated test suite across all 6 apps
python manage.py test apps -v 2

# Collect WhiteNoise static files for production
python manage.py collectstatic --noinput
```

---

## Production Deployment Checklist

1. Set strong `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=False`, `DJANGO_ALLOWED_HOSTS`, and `DJANGO_CSRF_TRUSTED_ORIGINS` in `.env` (or host environment).
2. Set `DATABASE_URL=postgresql://user:pass@host:5432/dbname` and install `psycopg[binary]` (or `psycopg2-binary`) for PostgreSQL.
3. Run `python manage.py migrate` and `python manage.py collectstatic --noinput` (served via WhiteNoise).
4. Configure persistent media storage (e.g., Cloudflare R2 / AWS S3 via `django-storages`) for `media/` (`avatars/members/`, `avatars/donors/`, `books/covers/`, `membership_books/`).
5. Run with Gunicorn / Uvicorn behind HTTPS reverse proxy (`gunicorn config.wsgi:application`).
