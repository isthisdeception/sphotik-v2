"""
SPHOTIK (স্ফটিক) — Dual-Path Membership Application Models
Path 1: Book Contribution (donate) with repeatable ApplicationBookItem + photos.
Path 2: Library Development Fund (fund) ৳300–৳3,000 with manual MFS TxnID.
"""

import random

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.core.constants import DISTRICT_CHOICES


def generate_application_code() -> str:
    year = timezone.localdate().year
    return f'APP-{year}-{random.randint(100, 999)}'


class MembershipApplication(models.Model):
    class Path(models.TextChoices):
        DONATE = 'donate', 'বই ডোনেশনের মাধ্যমে'
        FUND = 'fund', 'টাকা দিয়ে'

    class Status(models.TextChoices):
        PENDING = 'pending', 'যাচাইকরণ অপেক্ষমাণ'
        APPROVED = 'approved', 'অনুমোদিত'
        REJECTED = 'rejected', 'বাতিল'

    class BookDonationStatus(models.TextChoices):
        EMPTY = '', '—'
        ALREADY_DONATED = 'already_donated', 'ইতিমধ্যে বই ডোনেট করেছি'
        WANT_TO_DONATE = 'want_to_donate', 'বই ডোনেট করতে চাই'

    class HandoverMethod(models.TextChoices):
        EMPTY = '', '—'
        COURIER = 'courier', 'কুরিয়ারে পাঠাব'
        DHAKA_PICKUP = 'dhaka_pickup', 'ঢাকায় পিকআপ অনুরোধ'

    class PaymentMethod(models.TextChoices):
        EMPTY = '', '—'
        BKASH = 'bkash', 'বিকাশ'
        NAGAD = 'nagad', 'নগদ'
        ROCKET = 'rocket', 'রকেট'

    application_code = models.CharField('Application code', max_length=32, unique=True, blank=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='membership_applications',
        verbose_name='Applicant account',
    )
    path = models.CharField('Path', max_length=20, choices=Path.choices)
    status = models.CharField('Status', max_length=20, choices=Status.choices, default=Status.PENDING)

    # Contact info
    full_name_bn = models.CharField('Full name', max_length=150, blank=True)
    phone = models.CharField('Phone', max_length=25, blank=True)
    whatsapp_number = models.CharField('WhatsApp number (optional)', max_length=25, blank=True)
    district_bn = models.CharField('District', max_length=60, choices=DISTRICT_CHOICES, blank=True, default='ঢাকা')
    thana_bn = models.CharField('Thana / Upazila', max_length=100, blank=True)
    address_bn = models.CharField('Full address', max_length=255, blank=True)
    book_donation_status = models.CharField(
        'Book donation status',
        max_length=25,
        choices=BookDonationStatus.choices,
        blank=True,
        default=BookDonationStatus.EMPTY,
    )
    handover_method = models.CharField(
        'Handover method',
        max_length=20,
        choices=HandoverMethod.choices,
        blank=True,
        default=HandoverMethod.EMPTY,
    )

    # Values & Payment
    estimated_value_bdt = models.PositiveIntegerField('Estimated book value (BDT)', default=0)
    fund_amount_bdt = models.PositiveIntegerField('Development fund amount (BDT)', default=0)
    payment_method = models.CharField(
        'Payment method',
        max_length=50,
        blank=True,
        default='',
    )
    sender_phone = models.CharField('Sender phone', max_length=25, blank=True)
    transaction_id = models.CharField('Transaction ID', max_length=80, blank=True)

    non_refundable_accepted = models.BooleanField('Non-refundable accepted', default=False)
    submitted_at = models.DateTimeField('Submitted at', auto_now_add=True)

    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_applications',
        verbose_name='Reviewed by',
    )
    reviewed_at = models.DateTimeField('Reviewed at', null=True, blank=True)
    admin_note = models.TextField('Admin note', blank=True)

    class Meta:
        verbose_name = 'Membership application'
        verbose_name_plural = 'Membership applications'
        ordering = ['-submitted_at']

    def __str__(self):
        applicant = self.full_name_bn or (str(self.user) if self.user_id else self.phone or 'Guest')
        return f'{self.application_code} — {applicant} ({self.get_path_display()})'

    def save(self, *args, **kwargs):
        if not self.application_code:
            code = generate_application_code()
            while MembershipApplication.objects.filter(application_code=code).exists():
                code = generate_application_code()
            self.application_code = code
        super().save(*args, **kwargs)

    @property
    def payment_method_label(self) -> str:
        from apps.core.models import get_payment_method_label
        return get_payment_method_label(self.payment_method)

    @property
    def contribution_bdt(self) -> int:
        return self.estimated_value_bdt if self.path == self.Path.DONATE else self.fund_amount_bdt

    @property
    def potential_borrow_limit_bdt(self) -> int:
        cap = settings.SPHOTIK_RULES.get('MAX_BORROW_VALUE_BDT', 3000)
        return min(self.contribution_bdt, cap)


class ApplicationBookItem(models.Model):
    class Condition(models.TextChoices):
        LIKE_NEW = 'নতুনের মতো', 'নতুনের মতো'
        GOOD = 'ভালো', 'ভালো'
        READABLE = 'পড়ার যোগ্য', 'পড়ার যোগ্য'

    application = models.ForeignKey(
        MembershipApplication,
        on_delete=models.CASCADE,
        related_name='book_items',
        verbose_name='Application',
    )
    title_bn = models.CharField('Book title (Bangla)', max_length=220)
    author_bn = models.CharField('Author (Bangla)', max_length=180)
    mrp = models.PositiveIntegerField('MRP / estimated value (BDT)')
    condition_bn = models.CharField('Condition', max_length=30, choices=Condition.choices, default=Condition.GOOD)
    photo = models.ImageField(
        'Book photo (optional)',
        upload_to='membership_books/',
        blank=True,
        null=True,
    )

    class Meta:
        verbose_name = 'Application book item'
        verbose_name_plural = 'Application book items'
        ordering = ['id']

    def __str__(self):
        return f'{self.title_bn} (৳{self.mrp})'
