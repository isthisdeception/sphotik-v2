from django.contrib import admin

from apps.core.models import PaymentMethod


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
