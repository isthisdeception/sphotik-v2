"""
SPHOTIK (স্ফটিক) — Circulation Cart Models (Step 7)
Persistent database-backed unified Borrow + Buy-New cart per authenticated reader.
"""

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.library.models import Book


class Cart(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='cart',
        verbose_name='User',
    )
    updated_at = models.DateTimeField('Updated at', auto_now=True)

    class Meta:
        verbose_name = 'Cart'
        verbose_name_plural = 'Carts'

    def __str__(self):
        return f'Cart — {self.user}'

    @property
    def total_item_count(self) -> int:
        borrow_count = self.borrow_items.count()
        buy_count = sum(item.quantity for item in self.buy_items.all())
        return borrow_count + buy_count


class CartBorrowItem(models.Model):
    cart = models.ForeignKey(
        Cart,
        on_delete=models.CASCADE,
        related_name='borrow_items',
        verbose_name='Cart',
    )
    book = models.ForeignKey(
        Book,
        on_delete=models.CASCADE,
        related_name='cart_borrow_entries',
        verbose_name='Book',
    )
    added_at = models.DateTimeField('Added at', auto_now_add=True)

    class Meta:
        verbose_name = 'Cart borrow item'
        verbose_name_plural = 'Cart borrow items'
        unique_together = ('cart', 'book')
        ordering = ['added_at', 'id']

    def __str__(self):
        return f'{self.cart.user} [Borrow] {self.book.title_bn}'


class CartBuyItem(models.Model):
    cart = models.ForeignKey(
        Cart,
        on_delete=models.CASCADE,
        related_name='buy_items',
        verbose_name='Cart',
    )
    book = models.ForeignKey(
        Book,
        on_delete=models.CASCADE,
        related_name='cart_buy_entries',
        verbose_name='Book',
    )
    quantity = models.PositiveSmallIntegerField(
        'Quantity',
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    added_at = models.DateTimeField('Added at', auto_now_add=True)

    class Meta:
        verbose_name = 'Cart buy-new item'
        verbose_name_plural = 'Cart buy-new items'
        unique_together = ('cart', 'book')
        ordering = ['added_at', 'id']

    def __str__(self):
        return f'{self.cart.user} [Buy ×{self.quantity}] {self.book.title_bn}'

    @property
    def subtotal(self) -> int:
        return self.book.sale_price * self.quantity
