from django.contrib import admin

from apps.circulation.models import (
    Cart,
    CartBorrowItem,
    CartBuyItem,
    LoanOrder,
    LoanOrderBook,
    PurchasedBookItem,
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
    readonly_fields = ('order_code', 'ordered_at')
    inlines = [LoanOrderBookInline, PurchasedBookItemInline]


@admin.register(PurchasedBookItem)
class PurchasedBookItemAdmin(admin.ModelAdmin):
    list_display = ('title_bn_snapshot', 'user', 'order', 'quantity', 'subtotal_bdt', 'delivery_fee_bdt', 'purchased_at')
    search_fields = ('title_bn_snapshot', 'user__full_name_bn', 'order__order_code')
