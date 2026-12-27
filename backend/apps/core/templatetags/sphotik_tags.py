"""
SPHOTIK (স্ফটিক) — Formatting & Editorial Avatar Template Tags
Uses English numerals (0-9) everywhere with Bangladeshi BDT grouping and Bangla month names.
"""

from django import template

register = template.Library()

_BN_TO_EN = str.maketrans('০১২৩৪৫৬৭৮৯', '0123456789')

_BN_MONTHS = (
    '', 'জানুয়ারী', 'ফেব্রুয়ারি', 'মার্চ', 'এপ্রিল', 'মে', 'জুন',
    'জুলাই', 'আগস্ট', 'সেপ্টেম্বর', 'অক্টোবর', 'নভেম্বর', 'ডিসেম্বর',
)


def _south_asian_group(n: int) -> str:
    """Format non-negative integer using Bangladeshi/South Asian comma grouping (e.g. 1,25,000)."""
    s = str(abs(n))
    if len(s) <= 3:
        return s
    last_three = s[-3:]
    rest = s[:-3]
    parts = []
    while len(rest) > 2:
        parts.insert(0, rest[-2:])
        rest = rest[:-2]
    if rest:
        parts.insert(0, rest)
    return ','.join(parts) + ',' + last_three


@register.filter(name='to_bn')
def to_bn(value) -> str:
    """Normalize any Bangla digits to English ASCII digits 0-9 for display."""
    if value is None:
        return ''
    return str(value).translate(_BN_TO_EN)


@register.filter(name='format_bdt')
def format_bdt(amount) -> str:
    """Format numeric BDT amount with ৳ prefix, South Asian grouping, and English numerals."""
    if amount is None or amount == '':
        return '৳0'
    try:
        numeric = int(round(float(amount)))
    except (ValueError, TypeError):
        return f'৳{to_bn(amount)}'
    prefix = '-৳' if numeric < 0 else '৳'
    return prefix + _south_asian_group(numeric)


@register.filter(name='first_initial')
def first_initial(name) -> str:
    """Safely extract the first visible character of a Bangla or Latin name for avatar fallback."""
    if not name:
        return 'স'
    cleaned = str(name).strip()
    if not cleaned:
        return 'স'
    for ch in cleaned:
        if not ch.isspace():
            return ch.upper()
    return 'স'


@register.filter(name='format_date_bn')
def format_date_bn(value) -> str:
    """Format a Python date/datetime as '14 মার্চ 2024' using English numerals."""
    if not value:
        return '—'
    day = f'{value.day:02d}'
    month = _BN_MONTHS[value.month] if 1 <= value.month <= 12 else ''
    year = str(value.year)
    return f'{day} {month} {year}'


@register.filter(name='pad_bn')
def pad_bn(value, width=2) -> str:
    """Zero-pad an integer using English numerals (e.g. 1 -> '01')."""
    try:
        num = int(value)
        return str(num).zfill(int(width))
    except (ValueError, TypeError):
        return to_bn(value)
