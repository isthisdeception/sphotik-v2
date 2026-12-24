"""
SPHOTIK (স্ফটিক) — Bangla-Aware Unique Auto-Slug Generator
Automatically produces clean ASCII URL slugs from English or Bangla text
and guarantees uniqueness across the target model table.
"""

import uuid

from django.utils.text import slugify

_BN_TRANSLIT = {
    # Independent vowels
    'অ': 'o', 'আ': 'a', 'ই': 'i', 'ঈ': 'i', 'উ': 'u', 'ঊ': 'u',
    'ঋ': 'ri', 'এ': 'e', 'ঐ': 'oi', 'ও': 'o', 'ঔ': 'ou',
    # Vowel signs (kar)
    'া': 'a', 'ি': 'i', 'ী': 'i', 'ু': 'u', 'ূ': 'u',
    'ৃ': 'ri', 'ে': 'e', 'ৈ': 'oi', 'ো': 'o', 'ৌ': 'ou',
    # Consonants
    'ক': 'k', 'খ': 'kh', 'গ': 'g', 'ঘ': 'gh', 'ঙ': 'ng',
    'চ': 'ch', 'ছ': 'chh', 'জ': 'j', 'ঝ': 'jh', 'ঞ': 'n',
    'ট': 't', 'ঠ': 'th', 'ড': 'd', 'ঢ': 'dh', 'ণ': 'n',
    'ত': 't', 'থ': 'th', 'দ': 'd', 'ধ': 'dh', 'ন': 'n',
    'প': 'p', 'ফ': 'f', 'ব': 'b', 'ভ': 'bh', 'ম': 'm',
    'য': 'j', 'র': 'r', 'ল': 'l', 'শ': 'sh', 'ষ': 'sh',
    'স': 's', 'হ': 'h', 'ড়': 'r', 'ঢ়': 'rh', 'য়': 'y',
    'ড়': 'r', 'ঢ়': 'rh', 'য়': 'y', 'ৎ': 't',
    'ং': 'ng', 'ঃ': 'h', 'ঁ': '', '্': '',
    # Bangla digits
    '০': '0', '১': '1', '২': '2', '৩': '3', '৪': '4',
    '৫': '5', '৬': '6', '৭': '7', '৮': '8', '৯': '9',
}


def transliterate_bn_to_ascii(text: str) -> str:
    if not text:
        return ''
    out = []
    for ch in str(text):
        if ch in _BN_TRANSLIT:
            out.append(_BN_TRANSLIT[ch])
        else:
            out.append(ch)
    return ''.join(out)


def generate_unique_slug(instance, *candidates, max_length: int = 80, fallback: str = 'item') -> str:
    """Generate a unique ASCII slug for `instance` from the first usable candidate."""
    base = ''
    for candidate in candidates:
        if not candidate:
            continue
        raw = str(candidate).strip()
        if not raw:
            continue
        s = slugify(transliterate_bn_to_ascii(raw))
        if s:
            base = s[:max_length].strip('-')
            break

    if not base:
        base = f'{fallback}-{uuid.uuid4().hex[:6]}'

    model_cls = instance.__class__
    slug = base[:max_length]
    qs = model_cls.objects.all()
    if instance.pk:
        qs = qs.exclude(pk=instance.pk)

    counter = 2
    while qs.filter(slug=slug).exists():
        suffix = f'-{counter}'
        slug = f'{base[: max_length - len(suffix)].rstrip("-")}{suffix}'
        counter += 1

    return slug
