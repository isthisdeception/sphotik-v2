"""
SPHOTIK (স্ফটিক) — Signed Email Verification Utilities
Uses Django's cryptographic TimestampSigner (24-hour validity) and configured EMAIL_BACKEND.
"""

from django.conf import settings
from django.core.mail import send_mail
from django.core.signing import BadSignature, SignatureExpired, TimestampSigner
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User

_SIGNER_SALT = 'sphotik-email-verification-v1'


def make_email_verification_token(user: User) -> str:
    signer = TimestampSigner(salt=_SIGNER_SALT)
    payload = f'{user.pk}:{(user.email or "").lower()}'
    return signer.sign(payload)


def verify_email_token(token: str):
    """
    Validate a signed verification token.
    Returns (user, error_message_bn).
    """
    signer = TimestampSigner(salt=_SIGNER_SALT)
    max_age = getattr(settings, 'EMAIL_VERIFICATION_MAX_AGE_SECONDS', 60 * 60 * 24)
    try:
        unsigned = signer.unsign(token, max_age=max_age)
    except SignatureExpired:
        return None, 'ভেরিফিকেশন লিংকটির মেয়াদ শেষ হয়ে গেছে। অনুগ্রহ করে নতুন লিংক পাঠান।'
    except BadSignature:
        return None, 'ভেরিফিকেশন লিংকটি সঠিক নয়।'

    parts = unsigned.split(':', 1)
    if len(parts) != 2 or not parts[0].isdigit():
        return None, 'ভেরিফিকেশন লিংকটি সঠিক নয়।'

    user_id, signed_email = int(parts[0]), parts[1].strip().lower()
    user = User.objects.filter(pk=user_id).first()
    if not user or not user.email or user.email.lower() != signed_email:
        return None, 'এই ভেরিফিকেশন লিংকটি আর কার্যকর নয়।'

    if not user.email_verified:
        user.email_verified = True
        user.email_verified_at = timezone.now()
        user.save(update_fields=['email_verified', 'email_verified_at'])

    return user, ''


def build_verification_url(request, user: User) -> str:
    token = make_email_verification_token(user)
    path = reverse('accounts:verify_email', kwargs={'token': token})
    return request.build_absolute_uri(path)


def send_verification_email(request, user: User) -> str:
    """Send verification email and return the generated verification URL."""
    verify_url = build_verification_url(request, user)
    name = user.full_name_bn or user.email or 'পাঠক'

    subject = 'SPHOTIK — আপনার ইমেইল ভেরিফাই করুন (Verify your email)'
    message = (
        f'প্রিয় {name},\n\n'
        f'স্ফটিক (SPHOTIK)-এ অ্যাকাউন্ট তৈরি করার জন্য ধন্যবাদ।\n'
        f'আপনার ইমেইল ঠিকানা নিশ্চিত করতে নিচের লিংকে ক্লিক করুন (লিংকটি ২৪ ঘণ্টা কার্যকর থাকবে):\n\n'
        f'{verify_url}\n\n'
        f'আপনি যদি এই অ্যাকাউন্ট তৈরি না করে থাকেন, তবে ইমেইলটি উপেক্ষা করুন।\n\n'
        f'— SPHOTIK (স্ফটিক) লাইব্রেরি'
    )

    send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=False,
    )
    return verify_url
