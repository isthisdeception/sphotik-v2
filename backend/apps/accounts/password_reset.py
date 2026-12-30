"""
SPHOTIK (স্ফটিক) — Secure Single-Use Password Reset Utilities
Uses Django's default_token_generator (auto-invalidated once password changes).
"""

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.urls import reverse
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

from apps.accounts.models import User


def build_password_reset_url(request, user: User) -> str:
    uidb64 = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    path = reverse('accounts:password_reset_confirm', kwargs={'uidb64': uidb64, 'token': token})
    return request.build_absolute_uri(path)


def validate_password_reset_token(uidb64: str, token: str):
    """Return User if uidb64 + token are valid, else None."""
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.filter(pk=uid).first()
    except (TypeError, ValueError, OverflowError):
        return None

    if user and default_token_generator.check_token(user, token):
        return user
    return None


def send_password_reset_email(request, user: User) -> str:
    """Send password reset email and return generated reset URL."""
    reset_url = build_password_reset_url(request, user)
    name = user.full_name_bn or user.email or 'পাঠক'

    subject = 'SPHOTIK — পাসওয়ার্ড রিসেট করুন (Reset your password)'
    message = (
        f'প্রিয় {name},\n\n'
        f'আপনার স্ফটিক (SPHOTIK) অ্যাকাউন্টের পাসওয়ার্ড পরিবর্তন করার অনুরোধ পাওয়া গেছে।\n'
        f'নতুন পাসওয়ার্ড সেট করতে নিচের লিংকে ক্লিক করুন:\n\n'
        f'{reset_url}\n\n'
        f'আপনি যদি এই অনুরোধ না করে থাকেন, তবে ইমেইলটি উপেক্ষা করুন। আপনার বর্তমান পাসওয়ার্ড নিরাপদ থাকবে।\n\n'
        f'— SPHOTIK (স্ফটিক) লাইব্রেরি'
    )

    send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=False,
    )
    return reset_url
