"""
SPHOTIK (স্ফটিক) — Core Site Configuration Models
Database-driven PaymentMethod records managed via Django Admin so payment
providers, account numbers, types, and instructions are never hardcoded.
"""

from django.db import models

from apps.core.slugs import generate_unique_slug
from apps.core.templatetags.sphotik_tags import to_bn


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
    """Singleton DB config for editable courier charges and library service fee."""

    courier_dhaka_inside_bdt = models.PositiveIntegerField(
        'Inside Dhaka courier fee (BDT)',
        default=150,
        help_text='Up & down courier charge inside Dhaka City Corporation (৳).',
    )
    courier_dhaka_outside_bdt = models.PositiveIntegerField(
        'Outside Dhaka courier fee (BDT)',
        default=230,
        help_text='Up & down courier charge outside Dhaka (৳).',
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
        'Library service fee (BDT)',
        default=1,
        help_text='Per-order library service fee for borrowed books (৳).',
    )
    updated_at = models.DateTimeField('Updated at', auto_now=True)

    class Meta:
        verbose_name = 'Courier & Fee Setting'
        verbose_name_plural = 'Courier & Fee Settings'

    def __str__(self):
        return (
            f'Dhaka Inside: ৳{self.courier_dhaka_inside_bdt} · '
            f'Outside: ৳{self.courier_dhaka_outside_bdt} · '
            f'Service Fee: ৳{self.service_fee_bdt}'
        )

    def to_dict(self) -> dict:
        return {
            'courier_dhaka_inside_bdt': self.courier_dhaka_inside_bdt,
            'courier_dhaka_outside_bdt': self.courier_dhaka_outside_bdt,
            'dhaka_inside_note_bn': self.dhaka_inside_note_bn,
            'dhaka_outside_note_bn': self.dhaka_outside_note_bn,
            'service_fee_bdt': self.service_fee_bdt,
        }


def get_delivery_fee_config() -> DeliveryFeeConfig:
    """Return the singleton DeliveryFeeConfig row (auto-creating defaults if empty)."""
    from django.conf import settings

    defaults = {
        'courier_dhaka_inside_bdt': settings.SPHOTIK_RULES.get('COURIER_DHAKA_INSIDE_BDT', 150),
        'courier_dhaka_outside_bdt': settings.SPHOTIK_RULES.get('COURIER_DHAKA_OUTSIDE_BDT', 230),
        'service_fee_bdt': settings.SPHOTIK_RULES.get('SERVICE_FEE_BDT', 1),
    }
    try:
        cfg = DeliveryFeeConfig.objects.order_by('id').first()
        if cfg is None:
            cfg = DeliveryFeeConfig.objects.create(**defaults)
        return cfg
    except Exception:
        return DeliveryFeeConfig(**defaults)


def get_effective_rules() -> dict:
    """Return SPHOTIK_RULES merged with live database-edited courier & service fees."""
    from django.conf import settings

    rules = dict(settings.SPHOTIK_RULES)
    cfg = get_delivery_fee_config()
    rules['COURIER_DHAKA_INSIDE_BDT'] = cfg.courier_dhaka_inside_bdt
    rules['COURIER_DHAKA_OUTSIDE_BDT'] = cfg.courier_dhaka_outside_bdt
    rules['SERVICE_FEE_BDT'] = cfg.service_fee_bdt
    return rules
