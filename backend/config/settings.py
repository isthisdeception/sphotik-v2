"""
SPHOTIK (স্ফটিক) — Django Settings
Environment-driven settings for local development and production deployment.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# Load .env if present (git-ignored)
load_dotenv(BASE_DIR / '.env')

SECRET_KEY = os.getenv(
    'DJANGO_SECRET_KEY',
    'django-insecure-sphotik-local-dev-key-change-in-production'
)

DEBUG = os.getenv('DJANGO_DEBUG', 'True').lower() in ('1', 'true', 'yes', 'on')

ALLOWED_HOSTS = [
    h.strip() for h in os.getenv('DJANGO_ALLOWED_HOSTS', '127.0.0.1,localhost').split(',') if h.strip()
]

CSRF_TRUSTED_ORIGINS = [
    o.strip()
    for o in os.getenv('DJANGO_CSRF_TRUSTED_ORIGINS', 'http://127.0.0.1:8000,http://localhost:8000').split(',')
    if o.strip()
]

if DEBUG and not os.getenv('DJANGO_ALLOWED_HOSTS'):
    ALLOWED_HOSTS = ['*']

if DEBUG and not os.getenv('DJANGO_CSRF_TRUSTED_ORIGINS'):
    try:
        import socket
        for _ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            _origin = f'http://{_ip}:8000'
            if _origin not in CSRF_TRUSTED_ORIGINS:
                CSRF_TRUSTED_ORIGINS.append(_origin)
    except Exception:
        pass

# --------------------------------------------------------------------------
# Applications
# --------------------------------------------------------------------------
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # Sphotik modular apps
    'apps.core',
    'apps.accounts',
    'apps.library',
    'apps.donations',
    'apps.memberships',
    'apps.circulation',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'apps.core.context_processors.sphotik_globals',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'

# --------------------------------------------------------------------------
# Database (SQLite in dev; automatic PostgreSQL switch when DATABASE_URL is set)
# --------------------------------------------------------------------------
DATABASE_URL = os.getenv('DATABASE_URL', '').strip()
if DATABASE_URL and DATABASE_URL.startswith(('postgres://', 'postgresql://')):
    from urllib.parse import urlparse

    _parsed = urlparse(DATABASE_URL)
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': _parsed.path.lstrip('/'),
            'USER': _parsed.username or '',
            'PASSWORD': _parsed.password or '',
            'HOST': _parsed.hostname or 'localhost',
            'PORT': str(_parsed.port or 5432),
            'CONN_MAX_AGE': 60,
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }

# --------------------------------------------------------------------------
# Authentication & Password Validation
# --------------------------------------------------------------------------
AUTH_USER_MODEL = 'accounts.User'

AUTHENTICATION_BACKENDS = [
    'apps.accounts.backends.EmailOrPhoneBackend',
    'django.contrib.auth.backends.ModelBackend',
]

LOGIN_URL = '/login/'
LOGIN_REDIRECT_URL = '/'
LOGOUT_REDIRECT_URL = '/'

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 6}},
]

# --------------------------------------------------------------------------
# Localization (English Django Admin; Public Site UI is 100% Bangla)
# --------------------------------------------------------------------------
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Dhaka'
USE_I18N = True
USE_TZ = True

# --------------------------------------------------------------------------
# Static & Media Files (WhiteNoise-ready + User/Donor Profile Image Uploads)
# --------------------------------------------------------------------------
STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# Allow uploads up to 30 MB per image (and multi-photo batches) so custom 30 MB validation handles errors cleanly
DATA_UPLOAD_MAX_MEMORY_SIZE = 100 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 35 * 1024 * 1024

STORAGES = {
    'default': {
        'BACKEND': 'django.core.files.storage.FileSystemStorage',
    },
    'staticfiles': {
        'BACKEND': (
            'django.contrib.staticfiles.storage.StaticFilesStorage'
            if DEBUG
            else 'whitenoise.storage.CompressedManifestStaticFilesStorage'
        ),
    },
}

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
MESSAGE_STORAGE = 'django.contrib.messages.storage.cookie.CookieStorage'

# --------------------------------------------------------------------------
# Sphotik Locked Business Constants
# --------------------------------------------------------------------------
SPHOTIK_WHATSAPP_NUMBER = os.getenv('SPHOTIK_WHATSAPP_NUMBER', '8801711000000')
SPHOTIK_CONTACT_EMAIL = os.getenv('SPHOTIK_CONTACT_EMAIL', 'hello@sphotik.com')

# --------------------------------------------------------------------------
# Google OAuth 2.0 & Email Verification Settings
# --------------------------------------------------------------------------
GOOGLE_CLIENT_ID = os.getenv('GOOGLE_CLIENT_ID', '').strip()
GOOGLE_CLIENT_SECRET = os.getenv('GOOGLE_CLIENT_SECRET', '').strip()
GOOGLE_REDIRECT_URI = os.getenv('GOOGLE_REDIRECT_URI', '').strip()

EMAIL_BACKEND = os.getenv(
    'EMAIL_BACKEND',
    'django.core.mail.backends.console.EmailBackend'
    if DEBUG
    else 'django.core.mail.backends.smtp.EmailBackend',
)
EMAIL_HOST = os.getenv('EMAIL_HOST', 'smtp.gmail.com')
EMAIL_PORT = int(os.getenv('EMAIL_PORT', '587'))
EMAIL_USE_TLS = os.getenv('EMAIL_USE_TLS', 'True').lower() in ('1', 'true', 'yes', 'on')
EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD', '')
DEFAULT_FROM_EMAIL = os.getenv('DEFAULT_FROM_EMAIL', 'SPHOTIK <no-reply@sphotik.com>')
EMAIL_VERIFICATION_MAX_AGE_SECONDS = int(os.getenv('EMAIL_VERIFICATION_MAX_AGE_SECONDS', str(60 * 60 * 24)))

SPHOTIK_RULES = {
    'MAX_BORROW_BOOKS': 5,
    'MAX_BORROW_VALUE_BDT': 3000,
    'MIN_FUND_BDT': 300,
    'MAX_FUND_BDT': 3000,
    'MEMBERSHIP_YEARS': 3,
    'LOAN_DAYS': 30,
    'SERVICE_FEE_BDT': 1,
    'COURIER_DHAKA_INSIDE_BDT': 150,
    'COURIER_DHAKA_OUTSIDE_BDT': 230,
    'NEW_COPY_EXTRA_DELIVERY_BDT': 0,
}

# --------------------------------------------------------------------------
# Production Security Hardening (active automatically when DJANGO_DEBUG=False)
# --------------------------------------------------------------------------
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    X_FRAME_OPTIONS = 'DENY'
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    # Media Storage Note: for multi-instance production hosting, configure
    # django-storages (S3 / Cloudflare R2) in STORAGES['default'] for user/donor
    # profile_image and book photo uploads.

