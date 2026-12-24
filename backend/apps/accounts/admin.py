from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.html import format_html

from apps.accounts.models import DeliveryAddress, User


class DeliveryAddressInline(admin.TabularInline):
    model = DeliveryAddress
    extra = 0


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = (
        'avatar_preview',
        'full_name_bn',
        'phone',
        'email',
        'district_bn',
        'membership_status',
        'borrow_limit_bdt',
        'is_staff',
    )
    list_filter = ('membership_status', 'membership_path', 'district_bn', 'is_staff')
    search_fields = ('full_name_bn', 'phone', 'email', 'username')
    ordering = ('-date_joined',)
    inlines = [DeliveryAddressInline]

    fieldsets = (
        ('Account Credentials', {'fields': ('username', 'password', 'email', 'phone')}),
        ('Reader Profile & Photo', {'fields': ('full_name_bn', 'district_bn', 'profile_image')}),
        ('Membership', {
            'fields': (
                'membership_status',
                'membership_path',
                'borrow_limit_bdt',
                'membership_started_at',
                'membership_expires_at',
            ),
        }),
        ('Permissions', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Important Dates', {'fields': ('last_login', 'date_joined')}),
    )

    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('username', 'full_name_bn', 'email', 'phone', 'password1', 'password2'),
        }),
    )

    @admin.display(description='Avatar')
    def avatar_preview(self, obj):
        url = obj.get_avatar_url()
        if url:
            return format_html(
                '<img src="{}" style="width:32px;height:32px;border-radius:50%;object-fit:cover;border:1px solid #C8D9CC;">',
                url,
            )
        return '—'


@admin.register(DeliveryAddress)
class DeliveryAddressAdmin(admin.ModelAdmin):
    list_display = ('user', 'label_bn', 'district_bn', 'area_bn', 'phone', 'is_default')
    list_filter = ('district_bn', 'is_default')
    search_fields = ('user__full_name_bn', 'area_bn', 'address_line_bn', 'phone')
