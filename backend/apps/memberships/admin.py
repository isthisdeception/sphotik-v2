from django.contrib import admin, messages
from django.utils.html import format_html

from apps.memberships.models import ApplicationBookItem, MembershipApplication
from apps.memberships.services import approve_application, reject_application


class ApplicationBookItemInline(admin.TabularInline):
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


@admin.register(MembershipApplication)
class MembershipApplicationAdmin(admin.ModelAdmin):
    list_display = (
        'application_code',
        'user',
        'path',
        'contribution_display',
        'status',
        'payment_method',
        'transaction_id',
        'submitted_at',
    )
    list_filter = ('status', 'path', 'payment_method', 'district_bn')
    search_fields = ('application_code', 'user__full_name_bn', 'user__phone', 'user__email', 'transaction_id')
    readonly_fields = ('application_code', 'submitted_at', 'reviewed_by', 'reviewed_at')
    inlines = [ApplicationBookItemInline]
    actions = ('action_approve_applications', 'action_reject_applications')

    @admin.display(description='Amount / Value (BDT)')
    def contribution_display(self, obj):
        return obj.contribution_bdt

    @admin.action(description='Approve selected applications (activate 3-year membership & sync donor)')
    def action_approve_applications(self, request, queryset):
        count = 0
        for app in queryset.filter(status=MembershipApplication.Status.PENDING):
            approve_application(app, reviewer=request.user)
            count += 1
        self.message_user(
            request,
            f'Approved {count} membership application(s) and activated 3-year membership.',
            level=messages.SUCCESS,
        )

    @admin.action(description='Reject selected applications')
    def action_reject_applications(self, request, queryset):
        count = 0
        for app in queryset.filter(status=MembershipApplication.Status.PENDING):
            reject_application(app, reviewer=request.user)
            count += 1
        self.message_user(request, f'Rejected {count} membership application(s).', level=messages.WARNING)
