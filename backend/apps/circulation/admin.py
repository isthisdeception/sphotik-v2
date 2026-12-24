from django.contrib import admin

from apps.circulation.models import Cart, CartBorrowItem, CartBuyItem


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
