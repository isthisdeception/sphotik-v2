"""
SPHOTIK (স্ফটিক) — Library Catalog Models
Category, Book (with Bangla + Banglish search metadata & discounted new copy pricing),
SavedBook (bookmarks), and BookRequest.
"""

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.core.slugs import generate_unique_slug


class Category(models.Model):
    slug = models.SlugField(
        'Slug',
        max_length=80,
        unique=True,
        blank=True,
        help_text='Auto-generated from name when left blank.',
    )
    name_bn = models.CharField('Name (Bangla)', max_length=100)
    name_en = models.CharField('Name (English)', max_length=100, blank=True)
    display_order = models.PositiveSmallIntegerField('Display order', default=0)

    class Meta:
        verbose_name = 'Category'
        verbose_name_plural = 'Categories'
        ordering = ['display_order', 'id']

    def __str__(self):
        return self.name_bn

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = generate_unique_slug(
                self,
                self.name_en,
                self.name_bn,
                max_length=80,
                fallback='category',
            )
        super().save(*args, **kwargs)


class Book(models.Model):
    class CoverPalette(models.TextChoices):
        FOREST = 'cover-forest', 'গভীর বনসবুজ'
        TERRACOTTA = 'cover-terracotta', 'পোড়ামাটি'
        INDIGO = 'cover-indigo', 'নীলচে স্লেট'
        OCHRE = 'cover-ochre', 'গেরুয়া'
        SLATE = 'cover-slate', 'ছাই-সবুজ'
        PLUM = 'cover-plum', 'গাঢ় জাম'
        PARCHMENT = 'cover-parchment', 'পুরোনো কাগজ'
        CHARCOAL = 'cover-charcoal', 'কাঠকয়লা'

    slug = models.SlugField(
        'Slug',
        max_length=160,
        unique=True,
        blank=True,
        help_text='Auto-generated from book title when left blank.',
    )
    title_bn = models.CharField('Title (Bangla)', max_length=220)
    title_banglish = models.JSONField(
        'Banglish / English titles',
        default=list,
        blank=True,
        help_text='Example: ["jodyopi amar guru", "joddyopi"]',
    )
    author_bn = models.CharField('Author (Bangla)', max_length=180)
    author_banglish = models.JSONField(
        'Banglish / English author names',
        default=list,
        blank=True,
        help_text='Example: ["ahmad sofa", "ahmed chofa"]',
    )
    publisher_bn = models.CharField('Publisher (Bangla)', max_length=160, blank=True)
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name='books',
        verbose_name='Category',
    )
    pages = models.PositiveIntegerField('Pages', default=0)
    year = models.PositiveIntegerField('Publication year', default=2000)
    language_bn = models.CharField('Language', max_length=60, default='বাংলা')

    mrp = models.PositiveIntegerField('MRP (BDT)')
    sale_discount_percent = models.PositiveSmallIntegerField(
        'New copy discount (%)',
        default=20,
        validators=[MinValueValidator(0), MaxValueValidator(90)],
    )
    can_buy_new = models.BooleanField('Can buy new copy', default=True)

    total_copies = models.PositiveSmallIntegerField('Total copies', default=2)
    available_copies = models.PositiveSmallIntegerField('Available copies', default=2)

    cover_palette = models.CharField(
        'Fallback cover palette',
        max_length=32,
        choices=CoverPalette.choices,
        default=CoverPalette.FOREST,
    )
    cover_image = models.ImageField(
        'Cover image (optional)',
        upload_to='books/covers/',
        blank=True,
        null=True,
    )
    summary_bn = models.TextField('Summary (Bangla)', blank=True)
    is_featured = models.BooleanField('Featured', default=False)
    created_at = models.DateTimeField('Created at', auto_now_add=True)

    class Meta:
        verbose_name = 'Book'
        verbose_name_plural = 'Books'
        ordering = ['-created_at', 'id']

    def __str__(self):
        return f'{self.title_bn} — {self.author_bn}'

    def save(self, *args, **kwargs):
        if not self.slug:
            first_banglish = (
                self.title_banglish[0]
                if isinstance(self.title_banglish, list) and self.title_banglish
                else ''
            )
            self.slug = generate_unique_slug(
                self,
                first_banglish,
                self.title_bn,
                max_length=160,
                fallback='book',
            )
        super().save(*args, **kwargs)

    @property
    def sale_price(self) -> int:
        return int(round((self.mrp * (100 - self.sale_discount_percent)) / 100))

    @property
    def is_available(self) -> bool:
        return self.available_copies > 0

    def get_cover_url(self) -> str:
        if self.cover_image:
            try:
                return self.cover_image.url
            except ValueError:
                return ''
        return ''


class SavedBook(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='saved_books',
        verbose_name='User',
    )
    book = models.ForeignKey(
        Book,
        on_delete=models.CASCADE,
        related_name='saved_by',
        verbose_name='Book',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Saved book'
        verbose_name_plural = 'Saved books'
        unique_together = ('user', 'book')
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user} → {self.book.title_bn}'


class BookRequest(models.Model):
    class Status(models.TextChoices):
        RECEIVED = 'received', 'অনুরোধ গৃহীত'
        LISTED = 'listed', 'তালিকাভুক্ত'
        ADDED = 'added', 'লাইব্রেরিতে যুক্ত হয়েছে'

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='book_requests',
        verbose_name='User',
    )
    title_bn = models.CharField('Title (Bangla)', max_length=220)
    author_bn = models.CharField('Author (Bangla)', max_length=180)
    publisher_bn = models.CharField('Publisher', max_length=160, blank=True)
    note_bn = models.TextField('Note', blank=True)
    status = models.CharField(
        'Status',
        max_length=20,
        choices=Status.choices,
        default=Status.RECEIVED,
    )
    created_at = models.DateTimeField('Created at', auto_now_add=True)

    class Meta:
        verbose_name = 'Book request'
        verbose_name_plural = 'Book requests'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.title_bn} ({self.author_bn})'
