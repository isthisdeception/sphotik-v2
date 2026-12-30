from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.http import HttpResponseRedirect
from django.utils.html import format_html

from apps.core.models import DeliveryFeeConfig, PaymentMethod, get_delivery_fee_config


@admin.register(DeliveryFeeConfig)
class DeliveryFeeConfigAdmin(admin.ModelAdmin):
    list_display = (
        'config_label',
        'service_fee_bdt',
        'book_purchase_toggle',
        'dhaka_inside_send_fee_bdt',
        'dhaka_inside_return_fee_bdt',
        'inside_total_display',
        'dhaka_outside_send_fee_bdt',
        'dhaka_outside_return_fee_bdt',
        'outside_total_display',
        'updated_at',
    )
    list_display_links = ('config_label',)
    list_editable = (
        'service_fee_bdt',
        'dhaka_inside_send_fee_bdt',
        'dhaka_inside_return_fee_bdt',
        'dhaka_outside_send_fee_bdt',
        'dhaka_outside_return_fee_bdt',
    )
    readonly_fields = ('courier_dhaka_inside_bdt', 'courier_dhaka_outside_bdt', 'updated_at')
    fieldsets = (
        ('Library Maintenance Fee (লাইব্রেরি মেইনটেন্যান্স ফি)', {
            'fields': ('service_fee_bdt',),
            'description': 'Change the library maintenance fee anytime (e.g. ৳0, ৳1, ৳2, ৳5). Added only at checkout billing & order receipt; book pages always show ৳0.',
        }),
        ('Service Modules (সার্ভিস কন্ট্রোল)', {
            'fields': ('book_purchase_enabled',),
            'description': 'Uncheck (or use the 1-click button on the list page) to completely hide & disable book purchasing across the website.',
        }),
        ('Inside Dhaka (ঢাকার ভেতরে)', {
            'fields': (
                ('dhaka_inside_send_fee_bdt', 'dhaka_inside_return_fee_bdt', 'courier_dhaka_inside_bdt'),
                'dhaka_inside_note_bn',
            ),
            'description': 'Set Send & Return fees separately; Total (Send + Return) updates automatically on Save.',
        }),
        ('Outside Dhaka (ঢাকার বাইরে)', {
            'fields': (
                ('dhaka_outside_send_fee_bdt', 'dhaka_outside_return_fee_bdt', 'courier_dhaka_outside_bdt'),
                'dhaka_outside_note_bn',
                'updated_at',
            ),
            'description': 'Set Send & Return fees separately; Total (Send + Return) updates automatically on Save.',
        }),
    )

    def changelist_view(self, request, extra_context=None):
        if not DeliveryFeeConfig.objects.exists():
            get_delivery_fee_config()
        if request.method == 'POST' and '_toggle_book_purchase' in request.POST:
            if not self.has_change_permission(request):
                raise PermissionDenied
            pk = request.POST.get('_toggle_book_purchase')
            cfg = DeliveryFeeConfig.objects.filter(pk=pk).first()
            if cfg:
                cfg.book_purchase_enabled = not cfg.book_purchase_enabled
                cfg.save(update_fields=['book_purchase_enabled', 'updated_at'])
                if cfg.book_purchase_enabled:
                    self.message_user(
                        request,
                        'Book Purchase Service (বই কেনার সার্ভিস) is now ON (চালু করা হয়েছে).',
                        level=messages.SUCCESS,
                    )
                else:
                    self.message_user(
                        request,
                        'Book Purchase Service (বই কেনার সার্ভিস) is now OFF (বন্ধ করা হয়েছে).',
                        level=messages.WARNING,
                    )
            return HttpResponseRedirect(request.get_full_path())
        return super().changelist_view(request, extra_context=extra_context)

    @admin.display(description='Configuration')
    def config_label(self, obj):
        return 'Site & Courier Settings'

    @admin.display(description='Book Purchase (বই কেনা)')
    def book_purchase_toggle(self, obj):
        if obj.book_purchase_enabled:
            return format_html(
                '<span style="display:inline-flex;align-items:center;gap:6px;white-space:nowrap;">'
                '<span style="background:#DCFCE7;color:#166534;padding:2px 8px;border-radius:999px;font-size:11px;font-weight:700;">● ON</span>'
                '<button type="submit" name="_toggle_book_purchase" value="{}" '
                'style="padding:3px 9px;border-radius:5px;border:1px solid #DC2626;background:#FEF2F2;color:#B91C1C;font-size:11px;font-weight:600;cursor:pointer;">'
                'Turn OFF</button></span>',
                obj.pk,
            )
        return format_html(
            '<span style="display:inline-flex;align-items:center;gap:6px;white-space:nowrap;">'
            '<span style="background:#FEE2E2;color:#991B1B;padding:2px 8px;border-radius:999px;font-size:11px;font-weight:700;">● OFF</span>'
            '<button type="submit" name="_toggle_book_purchase" value="{}" '
            'style="padding:3px 9px;border-radius:5px;border:1px solid #15803D;background:#15803D;color:#FFFFFF;font-size:11px;font-weight:600;cursor:pointer;">'
            'Turn ON</button></span>',
            obj.pk,
        )

    @admin.display(description='Inside Total')
    def inside_total_display(self, obj):
        return f'৳{obj.courier_dhaka_inside_bdt}'

    @admin.display(description='Outside Total')
    def outside_total_display(self, obj):
        return f'৳{obj.courier_dhaka_outside_bdt}'

    def has_add_permission(self, request):
        return not DeliveryFeeConfig.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(PaymentMethod)
class PaymentMethodAdmin(admin.ModelAdmin):
    list_display = (
        'name_bn',
        'slug',
        'type_bn',
        'account_number',
        'is_active',
        'display_order',
        'updated_at',
    )
    list_editable = ('account_number', 'is_active', 'display_order')
    list_filter = ('is_active',)
    search_fields = ('name_bn', 'slug', 'account_number', 'type_bn')
    ordering = ('display_order', 'id')
    readonly_fields = ('slug', 'updated_at')
    fields = (
        'name_bn',
        'type_bn',
        'account_number',
        'account_number_bn',
        'instruction_bn',
        'is_active',
        'display_order',
        'slug',
        'updated_at',
    )
