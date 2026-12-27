from django.contrib import admin, messages
from django.utils.html import format_html

from apps.core.admin_mixins import (
    BilingualChoicesAdminMixin,
    bilingual_label,
    make_bilingual_filter,
)
from apps.memberships.models import ApplicationBookItem, MembershipApplication
from apps.memberships.services import approve_application, reject_application


class ApplicationBookItemInline(BilingualChoicesAdminMixin, admin.TabularInline):
    model = ApplicationBookItem
    extra = 0
    readonly_fields = ('photo_preview',)
    fields = ('photo_preview', 'title_bn', 'author_bn', 'mrp', 'condition_bn', 'photo')

    @admin.display(description='Photo')
    def photo_preview(self, obj):
        if obj.photo:
            return format_html(
                '<img src="{}" style="width:40px;height:56px;object-fit:cover;border-radius:4px;border:1px solid #E4E2DA;">',
                obj.photo.url,
            )
        return '—'


AppStatusFilter = make_bilingual_filter('status', 'Status', 'MembershipApplication')
AppPathFilter = make_bilingual_filter('path', 'Application path', 'MembershipApplication')
BookDonationStatusFilter = make_bilingual_filter('book_donation_status', 'Book donation status', 'MembershipApplication')


@admin.register(MembershipApplication)
class MembershipApplicationAdmin(BilingualChoicesAdminMixin, admin.ModelAdmin):
    list_display = (
        'application_code',
        'applicant_display',
        'phone',
        'whatsapp_number',
        'path_display',
        'details_display',
        'transaction_id',
        'status_display',
        'submitted_at',
    )
    list_filter = (AppStatusFilter, AppPathFilter, BookDonationStatusFilter, 'payment_method')
    search_fields = (
        'application_code',
        'full_name_bn',
        'phone',
        'whatsapp_number',
        'user__full_name_bn',
        'user__phone',
        'user__email',
        'transaction_id',
    )
    readonly_fields = ('application_code', 'submitted_at', 'reviewed_by', 'reviewed_at')
    fieldsets = (
        ('Application Overview', {
            'fields': ('application_code', 'status', 'path', 'user', 'submitted_at'),
        }),
        ('Applicant Contact', {
            'fields': ('full_name_bn', 'phone', 'whatsapp_number'),
        }),
        ('Book Donation Path', {
            'fields': ('book_donation_status', 'district_bn', 'thana_bn', 'address_bn', 'estimated_value_bdt'),
            'description': 'For book donation applicants: pickup address (when they want to donate) and verified book value (BDT).',
        }),
        ('Money / Fund Payment Path', {
            'fields': ('fund_amount_bdt', 'payment_method', 'transaction_id', 'sender_phone'),
        }),
        ('Review & Verification', {
            'fields': ('admin_note', 'reviewed_by', 'reviewed_at'),
        }),
    )
    inlines = [ApplicationBookItemInline]
    actions = ('action_approve_applications', 'action_reject_applications')

    @admin.display(description='Applicant')
    def applicant_display(self, obj):
        return obj.full_name_bn or (str(obj.user) if obj.user_id else '—')

    @admin.display(description='Path', ordering='path')
    def path_display(self, obj):
        return bilingual_label('MembershipApplication', 'path', obj.path)

    @admin.display(description='Status', ordering='status')
    def status_display(self, obj):
        return bilingual_label('MembershipApplication', 'status', obj.status)

    @admin.display(description='Details')
    def details_display(self, obj):
        if obj.path == MembershipApplication.Path.DONATE:
            if obj.book_donation_status:
                return bilingual_label('MembershipApplication', 'book_donation_status', obj.book_donation_status)
            return f'৳{obj.estimated_value_bdt}' if obj.estimated_value_bdt else 'Book Donation (বই ডোনেশন)'
        method = obj.payment_method_label if obj.payment_method else '—'
        return f'৳{obj.fund_amount_bdt} ({method})'

    @admin.action(description='Approve selected applications (activate 3-year membership & sync donor)')
    def action_approve_applications(self, request, queryset):
        count = 0
        for app in queryset.filter(status=MembershipApplication.Status.PENDING):
            approve_application(app, reviewer=request.user)
            count += 1
        self.message_user(
            request,
            f'Approved {count} membership application(s).',
            level=messages.SUCCESS,
        )

    @admin.action(description='Reject selected applications')
    def action_reject_applications(self, request, queryset):
        count = 0
        for app in queryset.filter(status=MembershipApplication.Status.PENDING):
            reject_application(app, reviewer=request.user)
            count += 1
        self.message_user(request, f'Rejected {count} membership application(s).', level=messages.WARNING)
