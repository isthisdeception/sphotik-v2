from django import forms
from django.contrib import admin, messages
from django.db.models import Count
from django.utils.html import format_html

from apps.core.admin_mixins import (
    BilingualChoicesAdminMixin,
    make_bilingual_filter,
)
from apps.core.images import process_book_photo, validate_image_file_size
from apps.library.models import Author, Book, BookRequest, Category, Publisher, SavedBook


class BookAdminForm(forms.ModelForm):
    class Meta:
        model = Book
        fields = '__all__'
        widgets = {
            'cover_image': forms.ClearableFileInput(attrs={'accept': 'image/*,.heic,.heif,.avif,.webp'}),
        }

    def clean_cover_image(self):
        img = self.cleaned_data.get('cover_image')
        if img and hasattr(img, 'size'):
            validate_image_file_size(img)
        return img

    def clean(self):
        cleaned = super().clean()
        total = cleaned.get('total_copies')
        avail = cleaned.get('available_copies')
        if total is not None and avail is not None and avail > total:
            self.add_error('available_copies', 'Available copies cannot exceed Total copies.')
        return cleaned


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('display_order', 'name_bn', 'name_en', 'books_count', 'slug')
    list_display_links = ('name_bn',)
    list_editable = ('display_order',)
    readonly_fields = ('slug',)
    fields = ('name_bn', 'name_en', 'display_order', 'slug')
    ordering = ('display_order', 'id')

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_books_count=Count('books'))

    @admin.display(description='Books', ordering='_books_count')
    def books_count(self, obj):
        return obj._books_count


@admin.register(Author)
class AuthorAdmin(admin.ModelAdmin):
    list_display = ('display_order', 'name_en', 'name_bn', 'books_count', 'slug')
    list_display_links = ('name_en', 'name_bn')
    list_editable = ('display_order',)
    search_fields = ('name_en', 'name_bn', 'slug')
    readonly_fields = ('slug',)
    fields = ('name_en', 'name_bn', 'bio_bn', 'display_order', 'slug')
    ordering = ('display_order', 'name_en', 'name_bn', 'id')

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_books_count=Count('books'))

    @admin.display(description='Books', ordering='_books_count')
    def books_count(self, obj):
        return obj._books_count


@admin.register(Publisher)
class PublisherAdmin(admin.ModelAdmin):
    list_display = (
        'display_order',
        'name_en',
        'name_bn',
        'default_discount_percent',
        'books_count',
        'slug',
    )
    list_display_links = ('name_en', 'name_bn')
    list_editable = ('default_discount_percent', 'display_order')
    search_fields = ('name_en', 'name_bn', 'slug')
    readonly_fields = ('slug',)
    fields = ('name_en', 'name_bn', 'default_discount_percent', 'display_order', 'slug')
    ordering = ('display_order', 'name_en', 'name_bn', 'id')
    actions = ('apply_publisher_discount_to_books',)

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_books_count=Count('books'))

    @admin.display(description='Books', ordering='_books_count')
    def books_count(self, obj):
        return obj._books_count

    @admin.action(description='Apply publisher discount to all books (clear per-book custom discounts)')
    def apply_publisher_discount_to_books(self, request, queryset):
        total_updated = 0
        for pub in queryset:
            total_updated += pub.books.update(sale_discount_percent=None)
        self.message_user(
            request,
            f'Updated {total_updated} book(s) to inherit their publisher discount automatically.',
            level=messages.SUCCESS,
        )


@admin.register(Book)
class BookAdmin(BilingualChoicesAdminMixin, admin.ModelAdmin):
    form = BookAdminForm
    list_display = (
        'cover_preview',
        'title_bn',
        'author',
        'publisher',
        'category',
        'mrp',
        'discount_display',
        'sale_price',
        'total_copies',
        'available_copies',
        'loaned_copies_display',
        'can_buy_new',
        'new_copy_stock',
        'is_featured',
    )
    list_editable = ('total_copies', 'available_copies', 'can_buy_new', 'new_copy_stock', 'is_featured')
    list_filter = ('category', 'author', 'publisher', 'can_buy_new', 'is_featured', 'cover_palette')
    search_fields = ('title_bn', 'author__name_bn', 'author_bn', 'publisher__name_bn', 'publisher_bn', 'slug')
    autocomplete_fields = ('author', 'publisher')
    readonly_fields = ('slug', 'created_at', 'effective_discount_preview', 'loaned_copies_display')
    fieldsets = (
        ('Book Details', {
            'fields': (
                'title_bn',
                'title_banglish',
                'author',
                'author_banglish',
                'publisher',
                'category',
                'summary_bn',
            ),
        }),
        ('Edition', {
            'fields': (
                ('pages', 'year', 'language_bn'),
                'is_featured',
            ),
        }),
        ('Library Stock (লাইব্রেরি স্টক — ধারের জন্য)', {
            'fields': (
                ('total_copies', 'available_copies', 'loaned_copies_display'),
            ),
            'description': 'Library borrowing copies only. "Loaned out (ধারে আছে)" is auto-calculated as Total − In stock.',
        }),
        ('New Copy Selling & Stock (নতুন কপি বিক্রয় ও স্টক)', {
            'fields': (
                ('can_buy_new', 'new_copy_stock'),
                ('mrp', 'sale_discount_percent', 'effective_discount_preview'),
            ),
            'description': 'Completely separate from Library Stock. Leave "New copies in stock" blank to source on order (unlimited), or enter a number to track & auto-decrement your own selling stock. Leave "Book custom discount (%)" blank to inherit Publisher discount.',
        }),
        ('Cover & System', {
            'fields': ('cover_image', 'cover_palette', 'slug', 'created_at'),
        }),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('author', 'publisher', 'category')

    def save_model(self, request, obj, form, change):
        if 'cover_image' in form.changed_data and obj.cover_image:
            processed = process_book_photo(obj.cover_image)
            obj.cover_image.save(processed.name, processed, save=False)
        super().save_model(request, obj, form, change)

    @admin.display(description='Loaned out (ধারে আছে)')
    def loaned_copies_display(self, obj):
        if not obj or obj.pk is None:
            return '0'
        loaned = obj.loaned_copies
        if loaned > 0:
            return format_html(
                '<span style="display:inline-block;padding:2px 8px;border-radius:999px;'
                'font-size:12px;font-weight:700;color:#B45309;background:#FEF3C7;">{}</span>',
                loaned,
            )
        return format_html('<span style="color:#64748b;font-weight:600;">{}</span>', 0)

    @admin.display(description='Discount')
    def discount_display(self, obj):
        if obj.sale_discount_percent is not None:
            return format_html(
                '<span style="font-weight:600;color:#154131;">{}%</span> '
                '<span style="font-size:11px;color:#64748b;">(Book)</span>',
                obj.sale_discount_percent,
            )
        if obj.publisher_id and obj.publisher:
            return format_html(
                '<span style="font-weight:600;color:#1D4ED8;">{}%</span> '
                '<span style="font-size:11px;color:#64748b;">(Publisher)</span>',
                obj.publisher.default_discount_percent,
            )
        return '0%'

    @admin.display(description='Effective discount & price')
    def effective_discount_preview(self, obj):
        if not obj or not obj.mrp:
            return '—'
        src = 'Book custom' if obj.sale_discount_percent is not None else 'Publisher default'
        return f'{obj.effective_discount_percent}% ({src}) → ৳{obj.sale_price}'

    @admin.display(description='Cover')
    def cover_preview(self, obj):
        url = obj.get_cover_url()
        if url:
            return format_html(
                '<img src="{}" style="width:28px;height:42px;object-fit:cover;border-radius:3px;border:1px solid #E4E2DA;">',
                url,
            )
        return format_html(
            '<span style="display:inline-block;width:28px;height:42px;border-radius:3px;border:1px solid #E4E2DA;background:#154131;color:#F7F6F2;font-size:9px;line-height:42px;text-align:center;">{}</span>',
            'SP',
        )


@admin.register(SavedBook)
class SavedBookAdmin(admin.ModelAdmin):
    list_display = ('user', 'book', 'created_at')
    search_fields = ('user__full_name_bn', 'book__title_bn')


BookRequestStatusFilter = make_bilingual_filter('status', 'Status', 'BookRequest')


@admin.register(BookRequest)
class BookRequestAdmin(BilingualChoicesAdminMixin, admin.ModelAdmin):
    list_display = ('title_bn', 'author_bn', 'publisher_bn', 'status', 'user', 'created_at')
    list_filter = (BookRequestStatusFilter,)
    list_editable = ('status',)
    search_fields = ('title_bn', 'author_bn', 'publisher_bn')
