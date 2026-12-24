"""
SPHOTIK (স্ফটিক) — Donor & DonatedBook Models
Supports donor profile images with automatic fallback to linked User.profile_image
and finally to the clean circular Bangla monogram avatar.
"""

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.core.constants import DISTRICT_CHOICES
from apps.library.models import Book


class Donor(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='donor_profile',
        verbose_name='Linked user',
    )
    display_name_bn = models.CharField('Display name (Bangla)', max_length=150)
    district_bn = models.CharField('District', max_length=60, choices=DISTRICT_CHOICES, default='ঢাকা')
    profile_image = models.ImageField(
        'Donor profile image',
        upload_to='avatars/donors/',
        blank=True,
        null=True,
        help_text='Optional; falls back to linked member profile photo or Bangla monogram.',
    )
    joined_date = models.DateField('Joined date', default=timezone.localdate)
    is_public = models.BooleanField('Visible on leaderboard', default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Donor'
        verbose_name_plural = 'Donors'
        ordering = ['-joined_date', 'id']

    def __str__(self):
        return f'{self.display_name_bn} ({self.district_bn})'

    @property
    def resolved_avatar_url(self) -> str:
        """Priority: 1) donor.profile_image -> 2) donor.user.profile_image -> 3) '' (monogram)."""
        if self.profile_image:
            try:
                return self.profile_image.url
            except ValueError:
                pass
        if self.user_id and self.user:
            return self.user.get_avatar_url()
        return ''


class DonatedBook(models.Model):
    class Condition(models.TextChoices):
        LIKE_NEW = 'নতুনের মতো', 'নতুনের মতো'
        GOOD = 'ভালো', 'ভালো'
        READABLE = 'পড়ার যোগ্য', 'পড়ার যোগ্য'

    donor = models.ForeignKey(
        Donor,
        on_delete=models.CASCADE,
        related_name='donated_books',
        verbose_name='Donor',
    )
    title_bn = models.CharField('Book title (Bangla)', max_length=220)
    author_bn = models.CharField('Author (Bangla)', max_length=180)
    mrp = models.PositiveIntegerField('MRP (BDT)', default=0)
    condition_bn = models.CharField(
        'Condition',
        max_length=30,
        choices=Condition.choices,
        default=Condition.GOOD,
    )
    donated_date = models.DateField('Donated date', default=timezone.localdate)
    cover_palette = models.CharField(
        'Fallback cover palette',
        max_length=32,
        choices=Book.CoverPalette.choices,
        default=Book.CoverPalette.FOREST,
    )
    cover_image = models.ImageField(
        'Book photo / cover (optional)',
        upload_to='donations/books/',
        blank=True,
        null=True,
    )
    linked_book = models.ForeignKey(
        Book,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='donation_records',
        verbose_name='Catalog book (optional)',
    )

    class Meta:
        verbose_name = 'Donated book'
        verbose_name_plural = 'Donated books'
        ordering = ['-donated_date', 'id']

    def __str__(self):
        return f'{self.title_bn} — {self.donor.display_name_bn}'

    def get_cover_url(self) -> str:
        if self.cover_image:
            try:
                return self.cover_image.url
            except ValueError:
                pass
        if self.linked_book_id and self.linked_book:
            return self.linked_book.get_cover_url()
        return ''
