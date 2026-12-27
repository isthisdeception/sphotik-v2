from django.contrib import admin

from apps.core.models import DeliveryFeeConfig, PaymentMethod


@admin.register(DeliveryFeeConfig)
class DeliveryFeeConfigAdmin(admin.ModelAdmin):
    list_display = (
        'config_label',
        'courier_dhaka_inside_bdt',
        'courier_dhaka_outside_bdt',
        'service_fee_bdt',
        'updated_at',
    )
    list_display_links = ('config_label',)
    list_editable = ('courier_dhaka_inside_bdt', 'courier_dhaka_outside_bdt', 'service_fee_bdt')
    readonly_fields = ('updated_at',)
    fields = (
        'courier_dhaka_inside_bdt',
        'dhaka_inside_note_bn',
        'courier_dhaka_outside_bdt',
        'dhaka_outside_note_bn',
        'service_fee_bdt',
        'updated_at',
    )

    @admin.display(description='Configuration')
    def config_label(self, obj):
        return 'Courier & Service Fees'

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
