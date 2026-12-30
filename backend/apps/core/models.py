"""
SPHOTIK (স্ফটিক) — Core Site Configuration Models
Database-driven PaymentMethod records managed via Django Admin so payment
providers, account numbers, types, and instructions are never hardcoded.
"""

from django.db import models

from apps.core.slugs import generate_unique_slug
from apps.core.templatetags.sphotik_tags import format_bdt, to_bn


class PaymentMethod(models.Model):
    slug = models.SlugField(
        'Identifier (slug)',
        max_length=50,
        unique=True,
        blank=True,
        help_text='Auto-generated automatically from the name.',
    )
    name_bn = models.CharField('Name (Bangla)', max_length=80, help_text='e.g. বিকাশ, নগদ, রকেট')
    type_bn = models.CharField(
        'Account type (Bangla)',
        max_length=100,
        blank=True,
        default='পার্সোনাল (সেন্ড মানি)',
        help_text='e.g. মার্চেন্ট / সেন্ড মানি, পার্সোনাল (সেন্ড মানি)',
    )
    account_number = models.CharField('Account number', max_length=60, help_text='e.g. 01711-000124')
    account_number_bn = models.CharField(
        'Account number (Bangla)',
        max_length=60,
        blank=True,
        help_text='Leave blank to auto-convert English digits to Bangla.',
    )
    instruction_bn = models.TextField(
        'Instruction (Bangla)',
        blank=True,
        help_text='Optional payment instruction shown to users.',
    )
    is_active = models.BooleanField('Active', default=True)
    display_order = models.PositiveSmallIntegerField('Display order', default=1)
    updated_at = models.DateTimeField('Updated at', auto_now=True)

    class Meta:
        verbose_name = 'Payment method'
        verbose_name_plural = 'Payment methods'
        ordering = ['display_order', 'id']

    def __str__(self):
        return f'{self.name_bn} ({self.account_number})'

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = generate_unique_slug(
                self,
                self.name_bn,
                max_length=50,
                fallback='payment',
            )
        if not self.account_number_bn and self.account_number:
            self.account_number_bn = to_bn(self.account_number)
        if not self.instruction_bn and self.name_bn:
            self.instruction_bn = f'{self.name_bn} থেকে সেন্ড মানি করে নিচে Transaction ID লিখুন।'
        super().save(*args, **kwargs)

    def to_dict(self) -> dict:
        return {
            'id': self.slug,
            'slug': self.slug,
            'name_bn': self.name_bn,
            'type_bn': self.type_bn,
            'account_number': to_bn(self.account_number),
            'account_number_bn': to_bn(self.account_number_bn or self.account_number),
            'instruction_bn': to_bn(self.instruction_bn),
        }


def get_active_payment_methods() -> list[dict]:
    """Return all active payment methods ordered by display_order."""
    return [pm.to_dict() for pm in PaymentMethod.objects.filter(is_active=True).order_by('display_order', 'id')]


def get_payment_method_label(slug: str) -> str:
    """Resolve a payment method slug to its Bangla display name from DB."""
    if not slug:
        return '—'
    pm = PaymentMethod.objects.filter(slug=slug).only('name_bn').first()
    return pm.name_bn if pm else slug


class DeliveryFeeConfig(models.Model):
    """Singleton DB config for editable send/return courier charges and library service fee."""

    dhaka_inside_send_fee_bdt = models.PositiveIntegerField(
        'Inside Dhaka — Send fee (BDT)',
        default=75,
        help_text='Courier charge to send books inside Dhaka (৳).',
    )
    dhaka_inside_return_fee_bdt = models.PositiveIntegerField(
        'Inside Dhaka — Return fee (BDT)',
        default=75,
        help_text='Courier charge to pick up / return books inside Dhaka (৳).',
    )
    courier_dhaka_inside_bdt = models.PositiveIntegerField(
        'Inside Dhaka total (BDT)',
        default=150,
        editable=False,
        help_text='Auto-calculated: Inside Dhaka Send + Return.',
    )

    dhaka_outside_send_fee_bdt = models.PositiveIntegerField(
        'Outside Dhaka — Send fee (BDT)',
        default=115,
        help_text='Courier charge to send books outside Dhaka (৳).',
    )
    dhaka_outside_return_fee_bdt = models.PositiveIntegerField(
        'Outside Dhaka — Return fee (BDT)',
        default=115,
        help_text='Courier charge to pick up / return books outside Dhaka (৳).',
    )
    courier_dhaka_outside_bdt = models.PositiveIntegerField(
        'Outside Dhaka total (BDT)',
        default=230,
        editable=False,
        help_text='Auto-calculated: Outside Dhaka Send + Return.',
    )

    dhaka_inside_note_bn = models.CharField(
        'Inside Dhaka subtitle (Bangla)',
        max_length=180,
        blank=True,
        default='ঢাকা সিটি কর্পোরেশন এলাকা · সাধারণত 24–48 ঘণ্টায় ডেলিভারি',
    )
    dhaka_outside_note_bn = models.CharField(
        'Outside Dhaka subtitle (Bangla)',
        max_length=180,
        blank=True,
        default='বাংলাদেশের যেকোনো জেলা ও উপজেলা · 2–4 কার্যদিবসে ডেলিভারি',
    )
    service_fee_bdt = models.PositiveIntegerField(
        'Library maintenance fee (BDT)',
        default=1,
        help_text='Dynamic per-order library maintenance fee added only at checkout billing (৳). Set 0, 1, 2, or any amount anytime.',
    )
    book_purchase_enabled = models.BooleanField(
        'Book Purchase Service (বই কেনার সার্ভিস)',
        default=True,
        help_text='Turn OFF to hide and disable all "Buy New Copy" options across the entire website.',
    )
    updated_at = models.DateTimeField('Updated at', auto_now=True)

    class Meta:
        verbose_name = 'Site & Courier Setting'
        verbose_name_plural = 'Site & Courier Settings'

    def save(self, *args, **kwargs):
        self.courier_dhaka_inside_bdt = int(self.dhaka_inside_send_fee_bdt or 0) + int(self.dhaka_inside_return_fee_bdt or 0)
        self.courier_dhaka_outside_bdt = int(self.dhaka_outside_send_fee_bdt or 0) + int(self.dhaka_outside_return_fee_bdt or 0)
        super().save(*args, **kwargs)

    def __str__(self):
        return (
            f'Library Fee: ৳{self.service_fee_bdt} · '
            f'Dhaka Inside: ৳{self.courier_dhaka_inside_bdt} '
            f'(Send ৳{self.dhaka_inside_send_fee_bdt} + Return ৳{self.dhaka_inside_return_fee_bdt}) · '
            f'Outside: ৳{self.courier_dhaka_outside_bdt} '
            f'(Send ৳{self.dhaka_outside_send_fee_bdt} + Return ৳{self.dhaka_outside_return_fee_bdt})'
        )

    def to_dict(self) -> dict:
        in_total = int(self.dhaka_inside_send_fee_bdt or 0) + int(self.dhaka_inside_return_fee_bdt or 0)
        out_total = int(self.dhaka_outside_send_fee_bdt or 0) + int(self.dhaka_outside_return_fee_bdt or 0)
        fee = int(self.service_fee_bdt or 0)
        return {
            'dhaka_inside_send_fee_bdt': self.dhaka_inside_send_fee_bdt,
            'dhaka_inside_return_fee_bdt': self.dhaka_inside_return_fee_bdt,
            'courier_dhaka_inside_bdt': in_total,
            'dhaka_outside_send_fee_bdt': self.dhaka_outside_send_fee_bdt,
            'dhaka_outside_return_fee_bdt': self.dhaka_outside_return_fee_bdt,
            'courier_dhaka_outside_bdt': out_total,
            'dhaka_inside_note_bn': self.dhaka_inside_note_bn,
            'dhaka_outside_note_bn': self.dhaka_outside_note_bn,
            'service_fee_bdt': fee,
            'library_fee_bdt': fee,
            'service_fee_bn': format_bdt(fee),
            'book_purchase_enabled': bool(self.book_purchase_enabled),
        }


def get_delivery_fee_config() -> DeliveryFeeConfig:
    """Return the singleton DeliveryFeeConfig row (auto-creating defaults if empty)."""
    from django.conf import settings

    default_in = settings.SPHOTIK_RULES.get('COURIER_DHAKA_INSIDE_BDT', 150)
    default_out = settings.SPHOTIK_RULES.get('COURIER_DHAKA_OUTSIDE_BDT', 230)
    defaults = {
        'dhaka_inside_send_fee_bdt': default_in // 2,
        'dhaka_inside_return_fee_bdt': default_in - (default_in // 2),
        'dhaka_outside_send_fee_bdt': default_out // 2,
        'dhaka_outside_return_fee_bdt': default_out - (default_out // 2),
        'service_fee_bdt': settings.SPHOTIK_RULES.get('SERVICE_FEE_BDT', 1),
    }
    try:
        cfg = DeliveryFeeConfig.objects.order_by('id').first()
        if cfg is None:
            cfg = DeliveryFeeConfig.objects.create(**defaults)
        return cfg
    except Exception:
        cfg = DeliveryFeeConfig(**defaults)
        cfg.courier_dhaka_inside_bdt = cfg.dhaka_inside_send_fee_bdt + cfg.dhaka_inside_return_fee_bdt
        cfg.courier_dhaka_outside_bdt = cfg.dhaka_outside_send_fee_bdt + cfg.dhaka_outside_return_fee_bdt
        return cfg


def is_book_purchase_enabled() -> bool:
    """Return True if the Book Purchase ('Buy New Copy') service is enabled in Admin."""
    return bool(get_delivery_fee_config().book_purchase_enabled)


def get_effective_rules() -> dict:
    """Return SPHOTIK_RULES merged with live database-edited send/return courier, fees & feature flags."""
    from django.conf import settings

    rules = dict(settings.SPHOTIK_RULES)
    cfg = get_delivery_fee_config()
    rules['COURIER_DHAKA_INSIDE_SEND_BDT'] = cfg.dhaka_inside_send_fee_bdt
    rules['COURIER_DHAKA_INSIDE_RETURN_BDT'] = cfg.dhaka_inside_return_fee_bdt
    rules['COURIER_DHAKA_INSIDE_BDT'] = cfg.courier_dhaka_inside_bdt
    rules['COURIER_DHAKA_OUTSIDE_SEND_BDT'] = cfg.dhaka_outside_send_fee_bdt
    rules['COURIER_DHAKA_OUTSIDE_RETURN_BDT'] = cfg.dhaka_outside_return_fee_bdt
    rules['COURIER_DHAKA_OUTSIDE_BDT'] = cfg.courier_dhaka_outside_bdt
    rules['SERVICE_FEE_BDT'] = int(cfg.service_fee_bdt or 0)
    rules['BOOK_PURCHASE_ENABLED'] = bool(cfg.book_purchase_enabled)
    return rules
