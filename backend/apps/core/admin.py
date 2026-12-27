from django.contrib import admin

from apps.core.models import DeliveryFeeConfig, PaymentMethod


@admin.register(DeliveryFeeConfig)
class DeliveryFeeConfigAdmin(admin.ModelAdmin):
    list_display = (
        'config_label',
        'dhaka_inside_send_fee_bdt',
        'dhaka_inside_return_fee_bdt',
        'inside_total_display',
        'dhaka_outside_send_fee_bdt',
        'dhaka_outside_return_fee_bdt',
        'outside_total_display',
        'service_fee_bdt',
        'updated_at',
    )
    list_display_links = ('config_label',)
    list_editable = (
        'dhaka_inside_send_fee_bdt',
        'dhaka_inside_return_fee_bdt',
        'dhaka_outside_send_fee_bdt',
        'dhaka_outside_return_fee_bdt',
        'service_fee_bdt',
    )
    readonly_fields = ('courier_dhaka_inside_bdt', 'courier_dhaka_outside_bdt', 'updated_at')
    fieldsets = (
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
            ),
            'description': 'Set Send & Return fees separately; Total (Send + Return) updates automatically on Save.',
        }),
        ('Library Service Fee', {
            'fields': ('service_fee_bdt', 'updated_at'),
        }),
    )

    @admin.display(description='Configuration')
    def config_label(self, obj):
        return 'Courier & Service Fees'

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
