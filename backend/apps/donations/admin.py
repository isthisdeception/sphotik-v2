from django import forms
from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.db.models import Count
from django.utils.html import format_html

from apps.core.images import process_avatar_image, process_book_photo, validate_image_file_size
from apps.donations.models import Donor, DonorPhoto


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleImageField(forms.FileField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault(
            'widget',
            MultipleFileInput(attrs={'accept': 'image/*,.heic,.heif,.avif,.webp', 'multiple': True}),
        )
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single_clean = super().clean
        if not data:
            return []
        items = data if isinstance(data, (list, tuple)) else [data]
        cleaned = []
        for item in items:
            if not item:
                continue
            f = single_clean(item, initial)
            validate_image_file_size(f)
            cleaned.append(f)
        return cleaned


class DonorAdminForm(forms.ModelForm):
    bulk_photos = MultipleImageField(
        label='Upload multiple book photos at once',
        required=False,
        help_text='Select one or more book images and click Save. All popular formats (JPG, PNG, HEIC, WebP, etc.) are automatically optimized.',
    )

    class Meta:
        model = Donor
        fields = (
            'display_name_bn',
            'district_bn',
            'books_donated_count',
            'joined_date',
            'profile_image',
            'is_public',
            'public_description_bn',
            'phone',
            'private_admin_note',
        )

    def clean_profile_image(self):
        img = self.cleaned_data.get('profile_image')
        if img and hasattr(img, 'size'):
            validate_image_file_size(img)
        return img


class DonorPhotoInlineForm(forms.ModelForm):
    class Meta:
        model = DonorPhoto
        fields = '__all__'
        widgets = {
            'image': forms.ClearableFileInput(attrs={'accept': 'image/*,.heic,.heif,.avif,.webp'}),
        }

    def clean_image(self):
        img = self.cleaned_data.get('image')
        if img and hasattr(img, 'size'):
            validate_image_file_size(img)
        return img


class DonorPhotoInline(admin.TabularInline):
    model = DonorPhoto
    form = DonorPhotoInlineForm
    extra = 1
    verbose_name = 'Donated book photo'
    verbose_name_plural = 'Donated book photos (add as many as needed)'
    readonly_fields = ('photo_preview', 'uploaded_at')
    fields = ('photo_preview', 'image', 'caption_bn', 'display_order', 'uploaded_at')

    @admin.display(description='Preview')
    def photo_preview(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="width:48px;height:60px;object-fit:cover;border-radius:4px;border:1px solid #E4E2DA;">',
                obj.image.url,
            )
        return '—'


@admin.register(Donor)
class DonorAdmin(admin.ModelAdmin):
    form = DonorAdminForm
    list_display = (
        'avatar_preview',
        'display_name_bn',
        'phone',
        'district_bn',
        'books_donated_count',
        'photos_count_display',
        'joined_date',
        'is_public',
    )
    list_display_links = ('avatar_preview', 'display_name_bn')
    list_editable = ('books_donated_count', 'is_public')
    list_filter = ('is_public', 'joined_date')
    search_fields = ('display_name_bn', 'phone', 'district_bn', 'public_description_bn', 'private_admin_note')
    ordering = ('-books_donated_count', '-joined_date', 'id')
    fieldsets = (
        ('Donor Info (Public)', {
            'fields': (
                ('display_name_bn', 'district_bn'),
                ('books_donated_count', 'joined_date'),
                ('profile_image', 'is_public'),
            ),
        }),
        ('Book Condition & Public Description (Shown on Website)', {
            'fields': ('public_description_bn',),
        }),
        ('Private Info (Admin Only — Never Shown Publicly)', {
            'fields': ('phone', 'private_admin_note'),
        }),
        ('Quick Multi-Photo Upload', {
            'fields': ('bulk_photos',),
            'description': 'Pick multiple book photos at once here, or manage individual photos & captions below.',
        }),
    )
    inlines = [DonorPhotoInline]

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .select_related('user')
            .annotate(_photos_count=Count('photos', distinct=True))
        )

    def save_model(self, request, obj, form, change):
        if 'profile_image' in form.changed_data and obj.profile_image:
            processed = process_avatar_image(obj.profile_image)
            obj.profile_image.save(processed.name, processed, save=False)
        super().save_model(request, obj, form, change)

        uploaded_files = form.cleaned_data.get('bulk_photos') or []
        if uploaded_files:
            start_order = obj.photos.count() + 1
            skipped = 0
            for offset, raw_img in enumerate(uploaded_files):
                try:
                    processed = process_book_photo(raw_img)
                    photo = DonorPhoto(donor=obj, display_order=start_order + offset)
                    photo.image.save(processed.name, processed, save=False)
                    photo.save()
                except ValidationError as exc:
                    skipped += 1
                    self.message_user(
                        request,
                        f'Skipped "{getattr(raw_img, "name", "image")}": {exc.messages[0]}',
                        level=messages.WARNING,
                    )
            if skipped == 0:
                self.message_user(
                    request,
                    f'Uploaded & optimized {len(uploaded_files)} book photo(s) to lightweight WebP.',
                    level=messages.SUCCESS,
                )

    def save_formset(self, request, form, formset, change):
        instances = formset.save(commit=False)
        for inst in instances:
            if isinstance(inst, DonorPhoto) and inst.image and not str(inst.image.name).lower().endswith('.webp'):
                try:
                    processed = process_book_photo(inst.image)
                    inst.image.save(processed.name, processed, save=False)
                except ValidationError as exc:
                    self.message_user(request, exc.messages[0], level=messages.WARNING)
                    continue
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

    @admin.display(description='Photos', ordering='_photos_count')
    def photos_count_display(self, obj):
        return getattr(obj, '_photos_count', 0)
