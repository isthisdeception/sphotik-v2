"""
SPHOTIK (স্ফটিক) — Custom User Model (with profile_image) & DeliveryAddress
"""

import re
import uuid

from django.conf import settings
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from apps.core.constants import DISTRICT_CHOICES, DIVISION_CHOICES

_BN_TO_EN = str.maketrans('০১২৩৪৫৬৭৮৯', '0123456789')


def normalize_bd_phone(raw: str) -> str:
    """Normalize Bangladeshi phone numbers (Bangla/English digits, +88, dashes) to 01XXXXXXXXX."""
    if not raw:
        return ''
    digits = re.sub(r'[^0-9]', '', str(raw).translate(_BN_TO_EN))
    if digits.startswith('8801') and len(digits) == 13:
        digits = digits[2:]
    elif digits.startswith('008801') and len(digits) == 15:
        digits = digits[4:]
    return digits


def is_valid_bd_phone(raw: str) -> bool:
    """Return True if normalized number matches Bangladeshi 11-digit mobile format (01[3-9]XXXXXXXX)."""
    norm = normalize_bd_phone(raw)
    return bool(re.fullmatch(r'01[3-9]\d{8}', norm))


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, username=None, email=None, phone=None, password=None, **extra_fields):
        norm_email = self.normalize_email(email).lower() if email else None
        norm_phone = normalize_bd_phone(phone) if phone else None

        if not username:
            username = norm_email or norm_phone or f'reader-{uuid.uuid4().hex[:10]}'

        user = self.model(
            username=username,
            email=norm_email,
            phone=norm_phone,
            **extra_fields,
        )
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_user(self, username=None, email=None, phone=None, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', False)
        extra_fields.setdefault('is_superuser', False)
        return self._create_user(username=username, email=email, phone=phone, password=password, **extra_fields)

    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('email_verified', True)
        extra_fields.setdefault('full_name_bn', 'অ্যাডমিন')
        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')
        return self._create_user(username=username, email=email, password=password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    """Custom Sphotik reader/member model supporting email/phone login, Google OAuth, and email verification."""

    class MembershipStatus(models.TextChoices):
        NONE = 'none', 'সদস্য নন'
        PENDING = 'pending', 'যাচাইকরণ অপেক্ষমাণ'
        ACTIVE = 'active', 'সক্রিয় সদস্য'
        EXPIRED = 'expired', 'মেয়াদোত্তীর্ণ'

    class MembershipPath(models.TextChoices):
        EMPTY = '', '—'
        DONATE = 'donate', 'বই প্রদান'
        FUND = 'fund', 'লাইব্রেরি উন্নয়ন তহবিল'

    class AuthProvider(models.TextChoices):
        MANUAL = 'manual', 'Manual'
        GOOGLE = 'google', 'Google'
        BOTH = 'both', 'Manual + Google'

    username = models.CharField('Username', max_length=150, unique=True)
    email = models.EmailField('Email', unique=True, null=True, blank=True)
    email_verified = models.BooleanField('Email verified', default=False)
    email_verified_at = models.DateTimeField('Email verified at', null=True, blank=True)
    google_sub = models.CharField('Google account ID', max_length=128, unique=True, null=True, blank=True)
    auth_provider = models.CharField(
        'Auth provider',
        max_length=20,
        choices=AuthProvider.choices,
        default=AuthProvider.MANUAL,
    )
    phone = models.CharField('Phone', max_length=20, unique=True, null=True, blank=True)
    full_name_bn = models.CharField('Full name (Bangla)', max_length=150, blank=True)
    district_bn = models.CharField('District', max_length=60, choices=DISTRICT_CHOICES, blank=True, default='ঢাকা')

    profile_image = models.ImageField(
        'Profile image',
        upload_to='avatars/members/',
        blank=True,
        null=True,
    )

    membership_status = models.CharField(
        'Membership status',
        max_length=20,
        choices=MembershipStatus.choices,
        default=MembershipStatus.NONE,
    )
    membership_path = models.CharField(
        'Membership path',
        max_length=20,
        choices=MembershipPath.choices,
        blank=True,
        default=MembershipPath.EMPTY,
    )
    borrow_limit_bdt = models.PositiveIntegerField(
        'Max borrow value (BDT)',
        default=0,
        help_text='Maximum total book price (৳) this member can borrow at once.',
    )
    max_borrow_books_limit = models.PositiveSmallIntegerField(
        'Max borrow books',
        default=5,
        help_text='Maximum number of books this member can borrow simultaneously.',
    )
    membership_started_at = models.DateTimeField('Membership started at', null=True, blank=True)
    membership_expires_at = models.DateTimeField('Membership expires at', null=True, blank=True)

    is_active = models.BooleanField('Active', default=True)
    is_staff = models.BooleanField('Staff status', default=False)
    date_joined = models.DateTimeField('Date joined', default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = 'username'
    REQUIRED_FIELDS = ['email']

    class Meta:
        verbose_name = 'User'
        verbose_name_plural = 'Users'
        ordering = ['-date_joined']

    def __str__(self):
        return self.full_name_bn or self.email or self.phone or self.username

    def clean(self):
        super().clean()
        if self.email:
            self.email = self.email.strip().lower()
        if self.phone:
            self.phone = normalize_bd_phone(self.phone)

    @property
    def is_membership_expired(self) -> bool:
        if self.membership_expires_at and self.membership_expires_at < timezone.now():
            return True
        return self.membership_status == self.MembershipStatus.EXPIRED

    @property
    def is_active_member(self) -> bool:
        return (
            self.membership_status == self.MembershipStatus.ACTIVE
            and not self.is_membership_expired
        )

    @property
    def effective_borrow_limit(self) -> int:
        if not self.is_active_member:
            return 0
        return int(self.borrow_limit_bdt or 0)

    @property
    def max_borrow_books(self) -> int:
        if not self.is_active_member:
            return 0
        return int(self.max_borrow_books_limit or 0)

    def get_avatar_url(self) -> str:
        if self.profile_image:
            try:
                return self.profile_image.url
            except ValueError:
                return ''
        return ''


class ActiveMember(User):
    """Proxy model providing a dedicated Active Members management view in Django Admin."""

    class Meta:
        proxy = True
        verbose_name = 'Active Member'
        verbose_name_plural = 'Active Members'
        ordering = ['-membership_started_at', '-date_joined']


class DeliveryAddress(models.Model):
    """Saved delivery addresses for a reader (strictly capped at 3 per user)."""

    MAX_ADDRESSES_PER_USER = 3

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='addresses',
        verbose_name='User',
    )
    label_bn = models.CharField('Label', max_length=60, default='বাসা')
    division_bn = models.CharField('Division', max_length=40, choices=DIVISION_CHOICES, default='ঢাকা')
    district_bn = models.CharField('District', max_length=60, choices=DISTRICT_CHOICES, default='ঢাকা')
    area_bn = models.CharField('Area / Thana', max_length=100)
    address_line_bn = models.CharField('Address line', max_length=255)
    phone = models.CharField('Phone', max_length=20)
    is_default = models.BooleanField('Default address', default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Delivery address'
        verbose_name_plural = 'Delivery addresses'
        ordering = ['-is_default', '-created_at']

    def __str__(self):
        return f'{self.label_bn} — {self.area_bn}, {self.district_bn}'

    def clean(self):
        super().clean()
        if self.phone:
            self.phone = normalize_bd_phone(self.phone)
        if not self.pk and self.user_id:
            existing = DeliveryAddress.objects.filter(user_id=self.user_id).count()
            if existing >= self.MAX_ADDRESSES_PER_USER:
                raise ValidationError('সর্বোচ্চ 3 টি ডেলিভারি ঠিকানা সংরক্ষণ করা যাবে।')

    def save(self, *args, **kwargs):
        self.full_clean()
        if not self.pk and not DeliveryAddress.objects.filter(user_id=self.user_id).exists():
            self.is_default = True
        super().save(*args, **kwargs)
        if self.is_default:
            DeliveryAddress.objects.filter(user_id=self.user_id).exclude(pk=self.pk).update(is_default=False)
