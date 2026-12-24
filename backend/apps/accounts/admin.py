from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.db.models import Count, Q
from django.utils import timezone
from django.utils.html import format_html

from apps.accounts.models import ActiveMember, DeliveryAddress, User
from apps.core.admin_mixins import (
    BilingualChoicesAdminMixin,
    bilingual_label,
    make_bilingual_filter,
)


class DeliveryAddressInline(admin.TabularInline):
    model = DeliveryAddress
    extra = 0


MembershipStatusFilter = make_bilingual_filter('membership_status', 'Membership status', 'User')
MembershipPathFilter = make_bilingual_filter('membership_path', 'Membership path', 'User')
AuthProviderFilter = make_bilingual_filter('auth_provider', 'Auth provider', 'User')


@admin.register(ActiveMember)
class ActiveMemberAdmin(BilingualChoicesAdminMixin, admin.ModelAdmin):
    list_display = (
        'avatar_preview',
        'member_name_display',
        'phone',
        'email',
        'email_verified',
        'membership_path_display',
        'currently_held_display',
        'borrow_limit_bdt',
        'max_borrow_books_limit',
        'membership_expires_at',
    )
    list_display_links = ('avatar_preview', 'member_name_display')
    list_editable = ('borrow_limit_bdt', 'max_borrow_books_limit')
    list_filter = (MembershipPathFilter, 'email_verified', 'district_bn', 'membership_expires_at')
    search_fields = ('full_name_bn', 'phone', 'email', 'username')
    ordering = ('-membership_started_at', '-date_joined')
    inlines = [DeliveryAddressInline]

    fieldsets = (
        ('Borrowing Limits (Per Member)', {
            'fields': ('borrow_limit_bdt', 'max_borrow_books_limit'),
            'description': 'Set custom maximum borrow value (৳) and maximum simultaneous books for this member.',
        }),
        ('Membership Status & Validity', {
            'fields': (
                'membership_status',
                'membership_path',
                'membership_started_at',
                'membership_expires_at',
            ),
        }),
        ('Member Profile & Verification', {
            'fields': (
                'full_name_bn',
                'phone',
                'email',
                'email_verified',
                'auth_provider',
                'district_bn',
                'profile_image',
            ),
        }),
    )

    def has_add_permission(self, request):
        return False

    def get_queryset(self, request):
        from apps.circulation.models import LoanOrder

        now = timezone.now()
        return (
            super()
            .get_queryset(request)
            .filter(membership_status=User.MembershipStatus.ACTIVE)
            .filter(Q(membership_expires_at__isnull=True) | Q(membership_expires_at__gte=now))
            .annotate(
                _held_books=Count(
                    'loan_orders__borrowed_books',
                    filter=~Q(loan_orders__status=LoanOrder.Status.COMPLETED),
                    distinct=True,
                )
            )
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

    @admin.display(description='Member', ordering='full_name_bn')
    def member_name_display(self, obj):
        return obj.full_name_bn or obj.username

    @admin.display(description='Path', ordering='membership_path')
    def membership_path_display(self, obj):
        return bilingual_label('User', 'membership_path', obj.membership_path)

    @admin.display(description='Currently Holding')
    def currently_held_display(self, obj):
        held = getattr(obj, '_held_books', 0)
        return format_html(
            '<span style="font-weight:600;color:{};">{} / {} books</span>',
            '#B45309' if held >= obj.max_borrow_books_limit else '#0F766E',
            held,
            obj.max_borrow_books_limit,
        )


@admin.register(User)
class UserAdmin(BilingualChoicesAdminMixin, BaseUserAdmin):
    list_display = (
        'avatar_preview',
        'full_name_bn',
        'phone',
        'email',
        'email_verified',
        'auth_provider_display',
        'membership_status_display',
        'borrow_limit_bdt',
        'max_borrow_books_limit',
        'is_staff',
    )
    list_editable = ('borrow_limit_bdt', 'max_borrow_books_limit')
    list_filter = (
        MembershipStatusFilter,
        MembershipPathFilter,
        AuthProviderFilter,
        'email_verified',
        'district_bn',
        'is_staff',
    )
    search_fields = ('full_name_bn', 'phone', 'email', 'username')
    ordering = ('-date_joined',)
    readonly_fields = ('email_verified_at', 'google_sub')
    inlines = [DeliveryAddressInline]
    actions = ('action_verify_emails',)

    fieldsets = (
        ('Account Credentials & Auth', {
            'fields': (
                'username',
                'password',
                'email',
                'email_verified',
                'email_verified_at',
                'auth_provider',
                'google_sub',
                'phone',
            ),
        }),
        ('Reader Profile & Photo', {'fields': ('full_name_bn', 'district_bn', 'profile_image')}),
        ('Membership & Per-Member Borrow Limits', {
            'fields': (
                'membership_status',
                'membership_path',
                'borrow_limit_bdt',
                'max_borrow_books_limit',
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

    @admin.display(description='Membership Status', ordering='membership_status')
    def membership_status_display(self, obj):
        return bilingual_label('User', 'membership_status', obj.membership_status)

    @admin.display(description='Auth', ordering='auth_provider')
    def auth_provider_display(self, obj):
        return bilingual_label('User', 'auth_provider', obj.auth_provider)

    @admin.action(description='Mark selected users as Email Verified')
    def action_verify_emails(self, request, queryset):
        updated = queryset.filter(email_verified=False).update(
            email_verified=True,
            email_verified_at=timezone.now(),
        )
        self.message_user(request, f'Verified email for {updated} user(s).', level=messages.SUCCESS)


@admin.register(DeliveryAddress)
class DeliveryAddressAdmin(admin.ModelAdmin):
    list_display = ('user', 'label_bn', 'district_bn', 'area_bn', 'phone', 'is_default')
    list_filter = ('district_bn', 'is_default')
    search_fields = ('user__full_name_bn', 'area_bn', 'address_line_bn', 'phone')
