"""
SPHOTIK (স্ফটিক) — Library Catalog Models
Category, Author, Publisher (with publisher-wide new-copy discount),
Book (with Bangla + Banglish search metadata & publisher/book discount pricing),
SavedBook (bookmarks), and BookRequest.
"""

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.core.slugs import generate_unique_slug, transliterate_bn_to_ascii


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


class Author(models.Model):
    slug = models.SlugField(
        'Slug',
        max_length=120,
        unique=True,
        blank=True,
        help_text='Auto-generated from author name when left blank.',
    )
    name_en = models.CharField('Name (Banglish / English)', max_length=160, blank=True)
    name_bn = models.CharField('Name (Bangla)', max_length=160)
    bio_bn = models.TextField('Short bio (Bangla)', blank=True)
    display_order = models.PositiveSmallIntegerField('Display order', default=0)

    class Meta:
        verbose_name = 'Author'
        verbose_name_plural = 'Authors'
        ordering = ['display_order', 'name_en', 'name_bn', 'id']

    def __str__(self):
        if self.name_en and self.name_bn:
            return f'{self.name_en} ({self.name_bn})'
        return self.name_en or self.name_bn

    def save(self, *args, **kwargs):
        if not self.name_en and self.name_bn:
            self.name_en = ' '.join(transliterate_bn_to_ascii(self.name_bn).split()).title()[:160]
        if not self.slug:
            self.slug = generate_unique_slug(
                self,
                self.name_en,
                self.name_bn,
                max_length=120,
                fallback='author',
            )
        is_update = self.pk is not None
        super().save(*args, **kwargs)
        if is_update:
            self.books.exclude(author_bn=self.name_bn).update(author_bn=self.name_bn)


class Publisher(models.Model):
    slug = models.SlugField(
        'Slug',
        max_length=120,
        unique=True,
        blank=True,
        help_text='Auto-generated from publisher name when left blank.',
    )
    name_en = models.CharField('Name (Banglish / English)', max_length=160, blank=True)
    name_bn = models.CharField('Name (Bangla)', max_length=160)
    default_discount_percent = models.PositiveSmallIntegerField(
        'Publisher discount (%)',
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(90)],
        help_text='Default discount (%) on new copies for all books of this publisher (used whenever a book does not set its own custom discount).',
    )
    display_order = models.PositiveSmallIntegerField('Display order', default=0)

    class Meta:
        verbose_name = 'Publisher'
        verbose_name_plural = 'Publishers'
        ordering = ['display_order', 'name_en', 'name_bn', 'id']

    def __str__(self):
        if self.name_en and self.name_bn:
            base = f'{self.name_en} ({self.name_bn})'
        else:
            base = self.name_en or self.name_bn
        if self.default_discount_percent:
            return f'{base} · {self.default_discount_percent}%'
        return base

    def save(self, *args, **kwargs):
        if not self.name_en and self.name_bn:
            self.name_en = ' '.join(transliterate_bn_to_ascii(self.name_bn).split()).title()[:160]
        if not self.slug:
            self.slug = generate_unique_slug(
                self,
                self.name_en,
                self.name_bn,
                max_length=120,
                fallback='publisher',
            )
        is_update = self.pk is not None
        super().save(*args, **kwargs)
        if is_update:
            self.books.exclude(publisher_bn=self.name_bn).update(publisher_bn=self.name_bn)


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
    author = models.ForeignKey(
        Author,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='books',
        verbose_name='Author',
    )
    author_bn = models.CharField('Author (Bangla)', max_length=180, blank=True)
    author_banglish = models.JSONField(
        'Banglish / English author names',
        default=list,
        blank=True,
        help_text='Example: ["ahmad sofa", "ahmed chofa"]',
    )
    publisher = models.ForeignKey(
        Publisher,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='books',
        verbose_name='Publisher',
    )
    publisher_bn = models.CharField('Publisher (Bangla)', max_length=160, blank=True)
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name='books',
        verbose_name='Category',
    )
    pages = models.PositiveIntegerField('Pages', default=0)
    year = models.PositiveIntegerField('Publication year', null=True, blank=True)
    language_bn = models.CharField('Language', max_length=60, default='বাংলা')

    mrp = models.PositiveIntegerField('MRP (BDT)')
    sale_discount_percent = models.PositiveSmallIntegerField(
        'Book custom discount (%)',
        null=True,
        blank=True,
        default=None,
        validators=[MinValueValidator(0), MaxValueValidator(90)],
        help_text='Optional: leave blank to automatically use the Publisher discount. Set a number (0–90) to override for this book only.',
    )
    can_buy_new = models.BooleanField('Can buy new copy', default=True)
    new_copy_stock = models.PositiveIntegerField(
        'New copies in stock',
        null=True,
        blank=True,
        default=None,
        help_text='Optional: leave blank if sourced on order (unlimited). Set a number (e.g. 10) to track & auto-decrement physical selling stock; 0 = out of stock.',
    )

    total_copies = models.PositiveSmallIntegerField('Library total copies', default=2)
    available_copies = models.PositiveSmallIntegerField('Library in stock', default=2)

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
    is_featured = models.BooleanField(
        'Featured',
        default=False,
        help_text='Show this book in the Homepage "নির্বাচিত সংগ্রহ" section (up to 8 books).',
    )
    created_at = models.DateTimeField('Created at', auto_now_add=True)

    class Meta:
        verbose_name = 'Book'
        verbose_name_plural = 'Books'
        ordering = ['-created_at', 'id']

    def __str__(self):
        return f'{self.title_bn} — {self.author_bn}'

    def save(self, *args, **kwargs):
        # Keep relational Author <-> author_bn in sync automatically
        if self.author_id and self.author:
            self.author_bn = self.author.name_bn
        elif self.author_bn and self.author_bn.strip():
            clean_author = self.author_bn.strip()
            first_en = (
                self.author_banglish[0]
                if isinstance(self.author_banglish, list) and self.author_banglish
                else ''
            )
            author_obj = Author.objects.filter(name_bn=clean_author).first()
            if author_obj is None:
                author_obj = Author.objects.create(name_bn=clean_author, name_en=first_en)
            self.author = author_obj
            self.author_bn = author_obj.name_bn

        # Keep relational Publisher <-> publisher_bn in sync automatically
        if self.publisher_id and self.publisher:
            self.publisher_bn = self.publisher.name_bn
        elif self.publisher_bn and self.publisher_bn.strip():
            clean_pub = self.publisher_bn.strip()
            pub_obj = Publisher.objects.filter(name_bn=clean_pub).first()
            if pub_obj is None:
                pub_obj = Publisher.objects.create(name_bn=clean_pub)
            self.publisher = pub_obj
            self.publisher_bn = pub_obj.name_bn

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
    def effective_discount_percent(self) -> int:
        if self.sale_discount_percent is not None:
            return int(self.sale_discount_percent)
        if self.publisher_id and self.publisher:
            return int(self.publisher.default_discount_percent or 0)
        return 0

    @property
    def sale_price(self) -> int:
        return int(round((self.mrp * (100 - self.effective_discount_percent)) / 100))

    @property
    def is_available(self) -> bool:
        return self.available_copies > 0

    @property
    def loaned_copies(self) -> int:
        return max(0, int(self.total_copies or 0) - int(self.available_copies or 0))

    @property
    def is_buyable_in_stock(self) -> bool:
        if not self.can_buy_new:
            return False
        if self.new_copy_stock is not None and self.new_copy_stock <= 0:
            return False
        return True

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
