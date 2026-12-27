"""
SPHOTIK (স্ফটিক) — Custom Book Donor & Unlimited Book Photo Gallery Models
Standalone admin-managed donor registry (no User account required):
- Public fields: name, location, total books donated, donation date, public description, photos, avatar
- Private (Admin-only) fields: phone, private_admin_note
"""

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.library.models import Book


class Donor(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='donor_profile',
        verbose_name='Linked user (optional)',
    )
    display_name_bn = models.CharField('Donor name', max_length=150)
    district_bn = models.CharField('Location / District', max_length=120, default='ঢাকা')
    phone = models.CharField(
        'Phone number (Private — Admin only)',
        max_length=30,
        blank=True,
        help_text='Visible ONLY in Django Admin. Never shown publicly on the website.',
    )
    books_donated_count = models.PositiveIntegerField(
        'Total books donated',
        default=0,
        help_text='Total number of books donated by this donor.',
    )
    joined_date = models.DateField('Donation date', default=timezone.localdate)
    public_description_bn = models.TextField(
        'Public description (shown on website)',
        blank=True,
        help_text='Book condition or short note visible publicly to website visitors.',
    )
    private_admin_note = models.TextField(
        'Private admin note (Admin only)',
        blank=True,
        help_text='Internal note visible ONLY in Django Admin. Never shown publicly.',
    )
    profile_image = models.ImageField(
        'Donor avatar photo (optional)',
        upload_to='avatars/donors/',
        blank=True,
        null=True,
        help_text='Optional donor avatar; falls back to Bangla monogram if blank.',
    )
    is_public = models.BooleanField('Visible on website', default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Book Donor'
        verbose_name_plural = 'Book Donors'
        ordering = ['-books_donated_count', '-joined_date', 'id']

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


class DonorPhoto(models.Model):
    """Unlimited book photos attached to a custom Donor record."""

    donor = models.ForeignKey(
        Donor,
        on_delete=models.CASCADE,
        related_name='photos',
        verbose_name='Donor',
    )
    image = models.ImageField(
        'Book photo',
        upload_to='donations/photos/',
    )
    caption_bn = models.CharField('Caption (optional)', max_length=180, blank=True)
    display_order = models.PositiveSmallIntegerField('Order', default=0)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Donated book photo'
        verbose_name_plural = 'Donated book photos'
        ordering = ['display_order', 'id']

    def __str__(self):
        return f'{self.donor.display_name_bn} — Photo #{self.pk or "new"}'


class DonatedBook(models.Model):
    """Legacy individual donated book record (retained for data backward compatibility)."""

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
