from django.contrib import admin, messages

from apps.circulation.models import (
    Cart,
    CartBorrowItem,
    CartBuyItem,
    LoanOrder,
    LoanOrderBook,
    LoanRenewalRequest,
    PurchasedBookItem,
    ReturnPickupRequest,
)
from apps.circulation.services import (
    approve_renewal_request,
    complete_order_and_restore_stock,
    mark_order_delivered,
    mark_order_dispatched,
)


class CartBorrowItemInline(admin.TabularInline):
    model = CartBorrowItem
    extra = 0


class CartBuyItemInline(admin.TabularInline):
    model = CartBuyItem
    extra = 0


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ('user', 'total_item_count', 'updated_at')
    search_fields = ('user__full_name_bn', 'user__email', 'user__phone')
    inlines = [CartBorrowItemInline, CartBuyItemInline]


class LoanOrderBookInline(admin.TabularInline):
    model = LoanOrderBook
    extra = 0
    readonly_fields = ('title_bn_snapshot', 'author_bn_snapshot', 'mrp_snapshot')


class PurchasedBookItemInline(admin.TabularInline):
    model = PurchasedBookItem
    extra = 0
    readonly_fields = ('title_bn_snapshot', 'unit_sale_price_bdt', 'quantity', 'subtotal_bdt', 'delivery_fee_bdt')


@admin.register(LoanOrder)
class LoanOrderAdmin(admin.ModelAdmin):
    list_display = (
        'order_code',
        'user',
        'status',
        'courier_zone',
        'payment_method',
        'total_payable_bdt',
        'due_date',
        'ordered_at',
    )
    list_filter = ('status', 'courier_zone', 'payment_method', 'delivery_district_bn')
    search_fields = ('order_code', 'user__full_name_bn', 'delivery_phone', 'mfs_trx_id')
    readonly_fields = ('order_code', 'ordered_at', 'delivered_at', 'completed_at')
    inlines = [LoanOrderBookInline, PurchasedBookItemInline]
    actions = (
        'action_mark_dispatched',
        'action_mark_delivered',
        'action_mark_completed_restore_stock',
    )

    @admin.action(description='Mark selected orders as Dispatched')
    def action_mark_dispatched(self, request, queryset):
        count = 0
        for order in queryset.exclude(status=LoanOrder.Status.COMPLETED):
            mark_order_dispatched(order)
            count += 1
        self.message_user(request, f'Marked {count} order(s) as Dispatched.', level=messages.SUCCESS)

    @admin.action(description='Mark selected orders as Delivered (start 30-day window)')
    def action_mark_delivered(self, request, queryset):
        count = 0
        for order in queryset.exclude(status=LoanOrder.Status.COMPLETED):
            mark_order_delivered(order)
            count += 1
        self.message_user(request, f'Marked {count} order(s) as Delivered with 30-day due date.', level=messages.SUCCESS)

    @admin.action(description='Mark selected orders as Completed & restore book stock')
    def action_mark_completed_restore_stock(self, request, queryset):
        count = 0
        for order in queryset.exclude(status=LoanOrder.Status.COMPLETED):
            complete_order_and_restore_stock(order)
            count += 1
        self.message_user(
            request,
            f'Completed {count} order(s) and restored borrowed book stock.',
            level=messages.SUCCESS,
        )


@admin.register(PurchasedBookItem)
class PurchasedBookItemAdmin(admin.ModelAdmin):
    list_display = ('title_bn_snapshot', 'user', 'order', 'quantity', 'subtotal_bdt', 'delivery_fee_bdt', 'purchased_at')
    search_fields = ('title_bn_snapshot', 'user__full_name_bn', 'order__order_code')


@admin.register(ReturnPickupRequest)
class ReturnPickupRequestAdmin(admin.ModelAdmin):
    list_display = ('order', 'preferred_date', 'time_slot_bn', 'status', 'created_at')
    list_filter = ('status', 'preferred_date')
    search_fields = ('order__order_code', 'pickup_address_bn')


@admin.register(LoanRenewalRequest)
class LoanRenewalRequestAdmin(admin.ModelAdmin):
    list_display = ('order', 'requested_extra_days', 'status', 'created_at')
    list_filter = ('status', 'requested_extra_days')
    search_fields = ('order__order_code', 'order__user__full_name_bn')
    actions = ('action_approve_renewals', 'action_reject_renewals')

    @admin.action(description='Approve selected renewal requests (extend due date)')
    def action_approve_renewals(self, request, queryset):
        count = 0
        for req in queryset.filter(status=LoanRenewalRequest.Status.PENDING):
            approve_renewal_request(req)
            count += 1
        self.message_user(request, f'Approved {count} renewal request(s) and extended due date.', level=messages.SUCCESS)

    @admin.action(description='Reject selected renewal requests')
    def action_reject_renewals(self, request, queryset):
        updated = queryset.filter(status=LoanRenewalRequest.Status.PENDING).update(
            status=LoanRenewalRequest.Status.REJECTED
        )
        self.message_user(request, f'Rejected {updated} renewal request(s).', level=messages.WARNING)
