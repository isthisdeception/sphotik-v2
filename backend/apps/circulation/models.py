"""
SPHOTIK (স্ফটিক) — Circulation Cart & LoanOrder Models (Steps 7–8)
Persistent DB Cart + LoanOrder, LoanOrderBook, and PurchasedBookItem snapshots.
"""

import random

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from apps.library.models import Book


def generate_order_code() -> str:
    year = timezone.localdate().year
    return f'SPH-{year}-{random.randint(1000, 9999)}'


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


class LoanOrder(models.Model):
    class CourierZone(models.TextChoices):
        DHAKA_INSIDE = 'dhaka_inside', 'ঢাকার ভেতরে (৳150)'
        DHAKA_OUTSIDE = 'dhaka_outside', 'ঢাকার বাইরে (৳230)'

    class PaymentMethod(models.TextChoices):
        COD = 'cod', 'ক্যাশ অন ডেলিভারি'
        MFS = 'mfs', 'অগ্রিম মোবাইল ব্যাংকিং'

    class Status(models.TextChoices):
        RECEIVED = 'received', 'অর্ডার গৃহীত হয়েছে'
        DISPATCHED = 'dispatched', 'বই পাঠানো হয়েছে (পথে আছে)'
        DELIVERED = 'delivered', 'আপনার হাতে আছে'
        RETURN_REQUESTED = 'return_requested', 'ফেরত পিকআপ অনুরোধ গৃহীত (কুরিয়ার নির্ধারণ অপেক্ষমাণ)'
        RETURN_COURIER_ASSIGNED = 'return_courier_assigned', 'ফেরত কুরিয়ার নির্ধারিত হয়েছে'
        COMPLETED = 'completed', 'লাইব্রেরিতে ফেরত সম্পন্ন'

    STEP_INDEX_MAP = {
        Status.RECEIVED: 1,
        Status.DISPATCHED: 2,
        Status.DELIVERED: 3,
        Status.RETURN_REQUESTED: 4,
        Status.RETURN_COURIER_ASSIGNED: 4,
        Status.COMPLETED: 5,
    }

    order_code = models.CharField('Order code', max_length=32, unique=True, blank=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='loan_orders',
        verbose_name='Member / User',
    )
    is_member_order = models.BooleanField(
        'Active library member',
        default=True,
        db_index=True,
        help_text='Checked if placed by an Active Library Member. Unchecked if placed by a Normal User (book purchase only).',
    )

    # Delivery address snapshot
    delivery_name_bn = models.CharField('Recipient name', max_length=150)
    delivery_phone = models.CharField('Delivery phone', max_length=25)
    delivery_whatsapp = models.CharField('WhatsApp number', max_length=25, blank=True)
    delivery_email = models.EmailField('Contact email', blank=True)
    delivery_division_bn = models.CharField('Division', max_length=50, blank=True, default='ঢাকা')
    delivery_district_bn = models.CharField('District', max_length=60, default='ঢাকা')
    delivery_area_bn = models.CharField('Area / Thana', max_length=100)
    delivery_address_line_bn = models.CharField('Address line', max_length=255)

    courier_zone = models.CharField(
        'Courier zone',
        max_length=20,
        choices=CourierZone.choices,
        default=CourierZone.DHAKA_INSIDE,
    )
    payment_method = models.CharField(
        'Payment method',
        max_length=20,
        choices=PaymentMethod.choices,
        default=PaymentMethod.COD,
    )
    mfs_provider = models.CharField('MFS provider', max_length=30, blank=True)
    mfs_sender_phone = models.CharField('MFS sender phone', max_length=25, blank=True)
    mfs_trx_id = models.CharField('MFS transaction ID', max_length=80, blank=True)

    service_fee_bdt = models.PositiveIntegerField('Library service fee (BDT)', default=1)
    courier_fee_bdt = models.PositiveIntegerField('Courier fee up/down (BDT)', default=150)
    buy_subtotal_bdt = models.PositiveIntegerField('New books subtotal (BDT)', default=0)
    total_payable_bdt = models.PositiveIntegerField('Total payable (BDT)', default=0)

    status = models.CharField(
        'Journey stage',
        max_length=32,
        choices=Status.choices,
        default=Status.RECEIVED,
    )
    courier_tracking_info = models.CharField(
        'Outbound courier & tracking',
        max_length=180,
        blank=True,
        default='কুরিয়ার বুকিং প্রক্রিয়াধীন',
    )
    return_courier_id = models.CharField(
        'Return courier ID',
        max_length=80,
        blank=True,
        default='',
        help_text='Courier / consignment ID for return pickup. Shown on the member profile so they can write it on the return parcel.',
    )
    return_courier_info = models.CharField(
        'Return courier & tracking',
        max_length=180,
        blank=True,
        default='',
    )
    admin_note = models.TextField('Admin note', blank=True)

    ordered_at = models.DateTimeField('Ordered at', auto_now_add=True)
    dispatched_at = models.DateTimeField('Dispatched at', null=True, blank=True)
    delivered_at = models.DateTimeField('Delivered at', null=True, blank=True)
    due_date = models.DateField('Due date', null=True, blank=True)
    return_requested_at = models.DateTimeField('Return requested at', null=True, blank=True)
    return_courier_assigned_at = models.DateTimeField('Return courier assigned at', null=True, blank=True)
    completed_at = models.DateTimeField('Returned to library at', null=True, blank=True)

    class Meta:
        verbose_name = 'Order'
        verbose_name_plural = 'Orders (সকল অর্ডার — ধার ও ক্রয়)'
        ordering = ['-ordered_at']

    def __str__(self):
        who = self.user if self.user_id else (self.delivery_name_bn or self.delivery_phone or 'Guest')
        return f'{self.order_code} — {who} ({self.get_status_display()})'

    def save(self, *args, **kwargs):
        if not self.order_code:
            code = generate_order_code()
            while LoanOrder.objects.filter(order_code=code).exists():
                code = generate_order_code()
            self.order_code = code
        super().save(*args, **kwargs)

    @property
    def step_index(self) -> int:
        return self.STEP_INDEX_MAP.get(self.status, 1)

    @property
    def days_remaining(self):
        if not self.due_date:
            return None
        return (self.due_date - timezone.localdate()).days

    @property
    def delivery_address_summary(self) -> str:
        return (
            f'{self.delivery_address_line_bn}, {self.delivery_area_bn}, '
            f'{self.delivery_district_bn} ({self.delivery_phone})'
        )

    @property
    def payment_summary_bn(self) -> str:
        if self.payment_method == self.PaymentMethod.MFS:
            provider = self.mfs_provider or 'মোবাইল ব্যাংকিং'
            return f'অগ্রিম {provider} (TrxID: {self.mfs_trx_id})'
        return 'ক্যাশ অন ডেলিভারি'

    @property
    def has_borrowed_books(self) -> bool:
        return self.borrowed_books.exists()


class LoanOrderBook(models.Model):
    order = models.ForeignKey(
        LoanOrder,
        on_delete=models.CASCADE,
        related_name='borrowed_books',
        verbose_name='Loan order',
    )
    book = models.ForeignKey(
        Book,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='loan_entries',
        verbose_name='Catalog book',
    )
    title_bn_snapshot = models.CharField('Title snapshot', max_length=220)
    author_bn_snapshot = models.CharField('Author snapshot', max_length=180)
    mrp_snapshot = models.PositiveIntegerField('MRP snapshot (BDT)')

    class Meta:
        verbose_name = 'Loan order book'
        verbose_name_plural = 'Loan order books'
        ordering = ['id']

    def __str__(self):
        return f'{self.order.order_code} — {self.title_bn_snapshot}'


class PurchasedBookItem(models.Model):
    order = models.ForeignKey(
        LoanOrder,
        on_delete=models.CASCADE,
        related_name='purchased_items',
        verbose_name='Order',
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='purchased_books',
        verbose_name='Buyer',
    )
    book = models.ForeignKey(
        Book,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='purchase_entries',
        verbose_name='Catalog book',
    )
    title_bn_snapshot = models.CharField('Title snapshot', max_length=220)
    author_bn_snapshot = models.CharField('Author snapshot', max_length=180)
    unit_sale_price_bdt = models.PositiveIntegerField('Unit discounted price (BDT)')
    quantity = models.PositiveSmallIntegerField('Quantity', default=1)
    subtotal_bdt = models.PositiveIntegerField('Subtotal (BDT)')
    delivery_fee_bdt = models.PositiveIntegerField('Extra delivery fee (BDT)', default=0)
    purchased_at = models.DateTimeField('Purchased at', auto_now_add=True)

    class Meta:
        verbose_name = 'Purchased new book'
        verbose_name_plural = 'Purchased new books'
        ordering = ['-purchased_at', 'id']

    def __str__(self):
        return f'{self.title_bn_snapshot} × {self.quantity} (৳{self.subtotal_bdt})'


class ReturnPickupRequest(models.Model):
    class Status(models.TextChoices):
        REQUESTED = 'requested', 'পিকআপ অনুরোধ গৃহীত (কুরিয়ার নির্ধারণ অপেক্ষমাণ)'
        SCHEDULED = 'scheduled', 'কুরিয়ার নির্ধারিত হয়েছে'
        PICKED_UP = 'picked_up', 'বই সংগ্রহ সম্পন্ন'

    order = models.OneToOneField(
        LoanOrder,
        on_delete=models.CASCADE,
        related_name='return_pickup',
        verbose_name='Loan order',
    )
    preferred_date = models.DateField('Preferred pickup date')
    time_slot_bn = models.CharField('Time slot', max_length=60, default='সকাল 10টা – দুপুর 2টা')
    pickup_address_bn = models.CharField('Pickup address', max_length=300)
    note_bn = models.CharField('Note', max_length=255, blank=True)
    status = models.CharField('Status', max_length=20, choices=Status.choices, default=Status.REQUESTED)
    created_at = models.DateTimeField('Requested at', auto_now_add=True)

    class Meta:
        verbose_name = 'Return pickup request'
        verbose_name_plural = 'Return pickup requests'
        ordering = ['-created_at']

    def __str__(self):
        return f'Return {self.order.order_code} ({self.preferred_date})'


class LoanRenewalRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'পর্যালোচনাধীন'
        APPROVED = 'approved', 'অনুমোদিত'
        REJECTED = 'rejected', 'বাতিল'

    order = models.ForeignKey(
        LoanOrder,
        on_delete=models.CASCADE,
        related_name='renewal_requests',
        verbose_name='Loan order',
    )
    requested_extra_days = models.PositiveSmallIntegerField(
        'Extra days requested',
        choices=((7, '7 দিন'), (15, '15 দিন')),
        default=15,
    )
    note_bn = models.TextField('Note', blank=True)
    status = models.CharField('Status', max_length=20, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField('Requested at', auto_now_add=True)

    class Meta:
        verbose_name = 'Loan renewal request'
        verbose_name_plural = 'Loan renewal requests'
        ordering = ['-created_at']

    def __str__(self):
        return f'Renew {self.order.order_code} (+{self.requested_extra_days}d)'
