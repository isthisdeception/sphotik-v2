"""
SPHOTIK (স্ফটিক) — Pure-Python Google OAuth 2.0 Integration
Uses Python stdlib urllib so zero third-party OAuth dependencies are required.
"""

import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User

GOOGLE_AUTH_URL = 'https://accounts.google.com/o/oauth2/v2/auth'
GOOGLE_TOKEN_URL = 'https://oauth2.googleapis.com/token'
GOOGLE_USERINFO_URL = 'https://openidconnect.googleapis.com/v1/userinfo'


class GoogleOAuthError(Exception):
    pass


def is_google_oauth_configured() -> bool:
    return bool(getattr(settings, 'GOOGLE_CLIENT_ID', '') and getattr(settings, 'GOOGLE_CLIENT_SECRET', ''))


def get_google_redirect_uri(request) -> str:
    configured = getattr(settings, 'GOOGLE_REDIRECT_URI', '').strip()
    if configured:
        return configured
    return request.build_absolute_uri(reverse('accounts:google_callback'))


def build_google_auth_url(request, state: str) -> str:
    params = {
        'client_id': settings.GOOGLE_CLIENT_ID,
        'redirect_uri': get_google_redirect_uri(request),
        'response_type': 'code',
        'scope': 'openid email profile',
        'state': state,
        'access_type': 'online',
        'prompt': 'select_account',
    }
    return f'{GOOGLE_AUTH_URL}?{urlencode(params)}'


def exchange_code_for_userinfo(code: str, redirect_uri: str) -> dict:
    """Exchange OAuth authorization code for Google OIDC userinfo dict."""
    token_data = urlencode({
        'code': code,
        'client_id': settings.GOOGLE_CLIENT_ID,
        'client_secret': settings.GOOGLE_CLIENT_SECRET,
        'redirect_uri': redirect_uri,
        'grant_type': 'authorization_code',
    }).encode('utf-8')

    token_req = Request(
        GOOGLE_TOKEN_URL,
        data=token_data,
        headers={'Content-Type': 'application/x-www-form-urlencoded'},
        method='POST',
    )
    try:
        with urlopen(token_req, timeout=10) as resp:
            token_payload = json.loads(resp.read().decode('utf-8'))
    except (HTTPError, URLError, ValueError) as exc:
        raise GoogleOAuthError('Google থেকে টোকেন যাচাই করা যায়নি। অনুগ্রহ করে আবার চেষ্টা করুন।') from exc

    access_token = token_payload.get('access_token')
    if not access_token:
        raise GoogleOAuthError('Google লগইন অসম্পূর্ণ হয়েছে। অনুগ্রহ করে আবার চেষ্টা করুন।')

    info_req = Request(
        GOOGLE_USERINFO_URL,
        headers={'Authorization': f'Bearer {access_token}'},
        method='GET',
    )
    try:
        with urlopen(info_req, timeout=10) as resp:
            userinfo = json.loads(resp.read().decode('utf-8'))
    except (HTTPError, URLError, ValueError) as exc:
        raise GoogleOAuthError('Google অ্যাকাউন্টের তথ্য পাওয়া যায়নি।') from exc

    if not userinfo.get('email'):
        raise GoogleOAuthError('Google অ্যাকাউন্ট থেকে ইমেইল ঠিকানা পাওয়া যায়নি।')

    return userinfo


def get_or_create_google_user(userinfo: dict) -> User:
    """Find or create a verified User from Google OIDC userinfo."""
    sub = (userinfo.get('sub') or '').strip()
    email = (userinfo.get('email') or '').strip().lower()
    name = (userinfo.get('name') or '').strip()
    now = timezone.now()

    user = None
    if sub:
        user = User.objects.filter(google_sub=sub).first()
    if user is None and email:
        user = User.objects.filter(email__iexact=email).first()

    if user is not None:
        updated_fields = []
        if sub and not user.google_sub:
            user.google_sub = sub
            updated_fields.append('google_sub')
        if not user.email_verified:
            user.email_verified = True
            user.email_verified_at = now
            updated_fields.extend(['email_verified', 'email_verified_at'])
        if name and not user.full_name_bn:
            user.full_name_bn = name
            updated_fields.append('full_name_bn')
        target_provider = (
            User.AuthProvider.BOTH
            if user.has_usable_password()
            else User.AuthProvider.GOOGLE
        )
        if user.auth_provider != target_provider:
            user.auth_provider = target_provider
            updated_fields.append('auth_provider')
        if updated_fields:
            user.save(update_fields=updated_fields)
        return user

    return User.objects.create_user(
        email=email,
        password=None,
        full_name_bn=name or email.split('@')[0],
        google_sub=sub or None,
        email_verified=True,
        email_verified_at=now,
        auth_provider=User.AuthProvider.GOOGLE,
    )
