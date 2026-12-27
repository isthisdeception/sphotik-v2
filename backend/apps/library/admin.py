from django import forms
from django.contrib import admin
from django.utils.html import format_html

from apps.core.admin_mixins import (
    BilingualChoicesAdminMixin,
    bilingual_label,
    make_bilingual_filter,
)
from apps.core.images import process_book_photo, validate_image_file_size
from apps.library.models import Book, BookRequest, Category, SavedBook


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


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('display_order', 'name_bn', 'name_en', 'slug')
    readonly_fields = ('slug',)
    fields = ('name_bn', 'name_en', 'display_order', 'slug')
    ordering = ('display_order', 'id')


@admin.register(Book)
class BookAdmin(BilingualChoicesAdminMixin, admin.ModelAdmin):
    form = BookAdminForm
    list_display = (
        'cover_preview',
        'title_bn',
        'author_bn',
        'category',
        'mrp',
        'sale_price',
        'available_copies',
        'can_buy_new',
        'is_featured',
    )
    list_editable = ('available_copies', 'can_buy_new', 'is_featured')
    list_filter = ('category', 'can_buy_new', 'is_featured', 'cover_palette')
    search_fields = ('title_bn', 'author_bn', 'publisher_bn', 'slug')
    readonly_fields = ('slug', 'created_at')

    def save_model(self, request, obj, form, change):
        if 'cover_image' in form.changed_data and obj.cover_image:
            processed = process_book_photo(obj.cover_image)
            obj.cover_image.save(processed.name, processed, save=False)
        super().save_model(request, obj, form, change)

    @admin.display(description='Cover')
    def cover_preview(self, obj):
        url = obj.get_cover_url()
        if url:
            return format_html(
                '<img src="{}" style="width:28px;height:42px;object-fit:cover;border-radius:3px;border:1px solid #E4E2DA;">',
                url,
            )
        return format_html(
            '<span style="display:inline-block;width:28px;height:42px;border-radius:3px;border:1px solid #E4E2DA;background:#154131;color:#F7F6F2;font-size:9px;line-height:42px;text-align:center;">SP</span>'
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
