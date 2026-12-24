from django.contrib import admin
from django.db.models import Count, Sum
from django.utils.html import format_html

from apps.core.admin_mixins import (
    BilingualChoicesAdminMixin,
    bilingual_label,
    make_bilingual_filter,
)
from apps.core.images import process_avatar_image, process_book_photo
from apps.donations.models import DonatedBook, Donor


class DonatedBookInline(BilingualChoicesAdminMixin, admin.TabularInline):
    model = DonatedBook
    extra = 1
    fields = ('title_bn', 'author_bn', 'mrp', 'condition_bn', 'donated_date', 'cover_palette', 'cover_image', 'linked_book')


@admin.register(Donor)
class DonorAdmin(admin.ModelAdmin):
    list_display = (
        'avatar_preview',
        'display_name_bn',
        'district_bn',
        'books_count',
        'total_donated_value',
        'joined_date',
        'is_public',
    )
    list_filter = ('district_bn', 'is_public')
    search_fields = ('display_name_bn', 'district_bn', 'user__full_name_bn', 'user__email')
    autocomplete_fields = ('user',)
    inlines = [DonatedBookInline]

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .select_related('user')
            .annotate(_books_count=Count('donated_books'), _total_val=Sum('donated_books__mrp'))
        )

    def save_model(self, request, obj, form, change):
        if 'profile_image' in form.changed_data and obj.profile_image:
            processed = process_avatar_image(obj.profile_image)
            obj.profile_image.save(processed.name, processed, save=False)
        super().save_model(request, obj, form, change)

    def save_formset(self, request, form, formset, change):
        instances = formset.save(commit=False)
        for inst in instances:
            if isinstance(inst, DonatedBook) and inst.cover_image and not str(inst.cover_image.name).endswith('.webp'):
                try:
                    processed = process_book_photo(inst.cover_image)
                    inst.cover_image.save(processed.name, processed, save=False)
                except Exception:
                    pass
            inst.save()
        for deleted in formset.deleted_objects:
            deleted.delete()
        formset.save_m2m()

    @admin.display(description='Avatar')
    def avatar_preview(self, obj):
        url = obj.resolved_avatar_url
        if url:
            return format_html(
                '<img src="{}" style="width:32px;height:32px;border-radius:50%;object-fit:cover;border:1px solid #C8D9CC;">',
                url,
            )
        return '—'

    @admin.display(description='Books', ordering='_books_count')
    def books_count(self, obj):
        return getattr(obj, '_books_count', 0)

    @admin.display(description='Value (BDT)', ordering='_total_val')
    def total_donated_value(self, obj):
        return getattr(obj, '_total_val', 0) or 0


DonatedConditionFilter = make_bilingual_filter('condition_bn', 'Condition', 'DonatedBook')


@admin.register(DonatedBook)
class DonatedBookAdmin(BilingualChoicesAdminMixin, admin.ModelAdmin):
    list_display = ('title_bn', 'author_bn', 'donor', 'mrp', 'condition_display', 'donated_date')
    list_filter = (DonatedConditionFilter, 'donor__district_bn')
    search_fields = ('title_bn', 'author_bn', 'donor__display_name_bn')

    @admin.display(description='Condition', ordering='condition_bn')
    def condition_display(self, obj):
        return bilingual_label('DonatedBook', 'condition_bn', obj.condition_bn)
