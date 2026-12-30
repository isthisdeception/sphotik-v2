"""
SPHOTIK (স্ফটিক) — Bangla + Banglish + English Phonetic Fuzzy Search Engine
Server-side port of the frontend phonetic normalization & ranked search algorithm.
"""

import re
from typing import Iterable, List, Optional

from django.db.models import Count, Q

from apps.core.slugs import transliterate_bn_to_ascii
from apps.library.models import Author, Book, Category, Publisher

_BN_TO_EN_DIGITS = str.maketrans('০১২৩৪৫৬৭৮৯', '0123456789')
_PUNCT_RE = re.compile(r'[.,/#!$%^&*;:{}=\-_`~()\'"।?!]+')
_SPACES_RE = re.compile(r'\s+')
_NON_LATIN_RE = re.compile(r'[^a-z0-9\s]')
_DOUBLE_CHAR_RE = re.compile(r'(.)\1+')
_VOWELS_RE = re.compile(r'[aeiou]')


def normalize_text(text: str) -> str:
    if not text:
        return ''
    s = str(text).translate(_BN_TO_EN_DIGITS).lower()
    s = _PUNCT_RE.sub(' ', s)
    return _SPACES_RE.sub(' ', s).strip()


def normalize_latin_phonetic(text: str) -> str:
    if not text:
        return ''
    s = text.lower()
    replacements = (
        ('chh', 'c'),
        ('ph', 'f'),
        ('bh', 'v'),
        ('sh', 's'),
        ('ch', 'c'),
        ('kh', 'k'),
        ('gh', 'g'),
        ('th', 't'),
        ('dh', 'd'),
        ('rh', 'r'),
        ('ee', 'i'),
        ('oo', 'u'),
        ('ou', 'o'),
        ('y', 'i'),
        ('w', 'o'),
    )
    for src, dst in replacements:
        s = s.replace(src, dst)
    s = _DOUBLE_CHAR_RE.sub(r'\1', s)
    s = _NON_LATIN_RE.sub(' ', s)
    return _SPACES_RE.sub(' ', s).strip()


def _bn_to_banglish(text: str) -> str:
    """Transliterate Bangla text to phonetic Banglish (handling silent bo-fola ্ব and jo-fola ্য)."""
    if not text:
        return ''
    cleaned = str(text).replace('্ব', '').replace('্য', 'y')
    return transliterate_bn_to_ascii(cleaned)


def consonant_skeleton(text: str) -> str:
    """Strip vowels from phonetically normalized Latin/Banglish text for vowel-tolerant Bangla matching."""
    ph = normalize_latin_phonetic(text)
    if not ph:
        return ''
    words = []
    for w in ph.split(' '):
        sk = _DOUBLE_CHAR_RE.sub(r'\1', _VOWELS_RE.sub('', w))
        words.append(sk if len(sk) >= 2 else w)
    return ' '.join(words)


def bounded_edit_distance(a: str, b: str) -> int:
    """Fast Levenshtein distance capped at >2 for single-typo resilience."""
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    if abs(len(a) - len(b)) > 2:
        return 3

    prev = list(range(len(b) + 1))
    curr = [0] * (len(b) + 1)
    for i, ch_a in enumerate(a, start=1):
        curr[0] = i
        for j, ch_b in enumerate(b, start=1):
            cost = 0 if ch_a == ch_b else 1
            curr[j] = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost)
        prev, curr = curr, prev
    return prev[-1]


def _as_list(val) -> List[str]:
    if not val:
        return []
    if isinstance(val, list):
        return [str(v) for v in val if v]
    return [str(val)]


def score_book_match(book: Book, raw_query: str) -> int:
    q = normalize_text(raw_query)
    if not q:
        return 1

    q_ph = normalize_latin_phonetic(q)
    tokens = [t for t in q.split(' ') if t]

    title_bn = normalize_text(book.title_bn)
    author_bn = normalize_text(book.author_bn)
    category_bn = normalize_text(book.category.name_bn if book.category_id else '')
    publisher_bn = normalize_text(book.publisher_bn)

    title_banglish = _as_list(book.title_banglish)
    if book.title_bn:
        title_banglish.append(_bn_to_banglish(book.title_bn))
    if book.slug:
        title_banglish.append(book.slug.replace('-', ' '))

    author_banglish = _as_list(book.author_banglish)
    if book.author_id and book.author:
        if book.author.name_en:
            author_banglish.append(book.author.name_en)
        if book.author.slug:
            author_banglish.append(book.author.slug.replace('-', ' '))
    if book.author_bn:
        author_banglish.append(_bn_to_banglish(book.author_bn))

    category_banglish = []
    if book.category_id and book.category:
        if book.category.name_en:
            category_banglish.append(book.category.name_en)
        if book.category.slug:
            category_banglish.append(book.category.slug.replace('-', ' '))
        if book.category.name_bn:
            category_banglish.append(_bn_to_banglish(book.category.name_bn))

    publisher_banglish = []
    if book.publisher_id and book.publisher:
        if book.publisher.name_en:
            publisher_banglish.append(book.publisher.name_en)
        if book.publisher.slug:
            publisher_banglish.append(book.publisher.slug.replace('-', ' '))
    if book.publisher_bn:
        publisher_banglish.append(_bn_to_banglish(book.publisher_bn))

    q_sk = consonant_skeleton(q)

    score = 0

    # 1. Direct Bangla / digit title matches
    if title_bn == q:
        score += 120
    elif title_bn.startswith(q):
        score += 95
    elif q in title_bn:
        score += 75

    # 2. Direct Bangla author, category & publisher matches
    if author_bn == q:
        score += 90
    elif author_bn.startswith(q):
        score += 72
    elif q in author_bn:
        score += 58

    if category_bn and q in category_bn:
        score += 35
    if publisher_bn and q in publisher_bn:
        score += 30

    # 3. Banglish / English title matches (direct + phonetic + consonant skeleton)
    for variant_raw in title_banglish:
        variant = normalize_text(variant_raw)
        variant_ph = normalize_latin_phonetic(variant)
        variant_sk = consonant_skeleton(variant)
        if variant == q:
            score = max(score, 115)
        elif variant.startswith(q):
            score = max(score, 90)
        elif q in variant:
            score = max(score, 72)
        elif q_ph and variant_ph.startswith(q_ph):
            score = max(score, 80)
        elif q_ph and q_ph in variant_ph:
            score = max(score, 64)
        elif q_sk and len(q_sk) >= 3 and q_sk in variant_sk:
            score = max(score, 58)

    # 4. Banglish / English author matches (direct + phonetic + consonant skeleton)
    for variant_raw in author_banglish:
        variant = normalize_text(variant_raw)
        variant_ph = normalize_latin_phonetic(variant)
        variant_sk = consonant_skeleton(variant)
        if variant == q:
            score = max(score, 95)
        elif variant.startswith(q):
            score = max(score, 76)
        elif q in variant:
            score = max(score, 60)
        elif q_ph and variant_ph.startswith(q_ph):
            score = max(score, 68)
        elif q_ph and q_ph in variant_ph:
            score = max(score, 54)
        elif q_sk and len(q_sk) >= 3 and q_sk in variant_sk:
            score = max(score, 48)

    # 4b. Banglish / English category & publisher matches
    for variant_raw in category_banglish:
        variant = normalize_text(variant_raw)
        variant_ph = normalize_latin_phonetic(variant)
        variant_sk = consonant_skeleton(variant)
        if variant == q or (q_ph and variant_ph == q_ph):
            score = max(score, 42)
        elif q in variant or (q_ph and q_ph in variant_ph) or (q_sk and len(q_sk) >= 3 and q_sk in variant_sk):
            score = max(score, 34)

    for variant_raw in publisher_banglish:
        variant = normalize_text(variant_raw)
        variant_ph = normalize_latin_phonetic(variant)
        variant_sk = consonant_skeleton(variant)
        if variant == q or (q_ph and variant_ph == q_ph):
            score = max(score, 40)
        elif q in variant or (q_ph and q_ph in variant_ph) or (q_sk and len(q_sk) >= 3 and q_sk in variant_sk):
            score = max(score, 30)

    # 5. Multi-word token & typo-tolerant matching across all searchable fields
    if score == 0 and tokens:
        haystack_parts = [title_bn, author_bn, category_bn, publisher_bn]
        haystack_parts.extend(normalize_text(v) for v in title_banglish)
        haystack_parts.extend(normalize_text(v) for v in author_banglish)
        haystack_parts.extend(normalize_text(v) for v in category_banglish)
        haystack_parts.extend(normalize_text(v) for v in publisher_banglish)
        haystack_raw = ' '.join(p for p in haystack_parts if p)
        haystack_ph = normalize_latin_phonetic(haystack_raw)
        haystack_sk = consonant_skeleton(haystack_raw)
        haystack_words = [w for w in haystack_ph.split(' ') if w]

        matched = 0.0
        for tok in tokens:
            tok_ph = normalize_latin_phonetic(tok)
            tok_sk = consonant_skeleton(tok)
            if tok in haystack_raw or (tok_ph and tok_ph in haystack_ph) or (tok_sk and len(tok_sk) >= 3 and tok_sk in haystack_sk):
                matched += 1.0
            elif tok_ph and len(tok_ph) >= 4:
                if any(len(w) >= 4 and bounded_edit_distance(tok_ph, w) <= 1 for w in haystack_words):
                    matched += 0.8

        if matched > 0 and matched >= len(tokens) * 0.65:
            score = int(round(45 * (matched / len(tokens))))

    return score


def search_books(
    query: str = '',
    category_slug: Optional[str] = None,
    category_slugs: Optional[Iterable[str]] = None,
    author_slug: Optional[str] = None,
    publisher_slug: Optional[str] = None,
    available_only: bool = False,
    buyable_only: bool = False,
    sort: str = 'newest',
    limit: Optional[int] = None,
) -> List[Book]:
    """Filter and rank library books across Bangla, Banglish, and English queries."""
    qs = Book.objects.select_related('category', 'author', 'publisher').all()

    slugs = set()
    if category_slug and category_slug != 'all':
        slugs.add(category_slug)
    if category_slugs:
        slugs.update(s for s in category_slugs if s and s != 'all')
    if slugs:
        qs = qs.filter(category__slug__in=slugs)

    if author_slug:
        qs = qs.filter(author__slug=author_slug)
    if publisher_slug:
        qs = qs.filter(publisher__slug=publisher_slug)

    if available_only:
        qs = qs.filter(available_copies__gt=0)
    if buyable_only:
        qs = qs.filter(can_buy_new=True).filter(Q(new_copy_stock__isnull=True) | Q(new_copy_stock__gt=0))

    books = list(qs)
    trimmed = (query or '').strip()

    if trimmed:
        ranked = []
        for book in books:
            s = score_book_match(book, trimmed)
            if s > 0:
                ranked.append((book, s))
        ranked.sort(key=lambda pair: (-pair[1], pair[0].id))
        books = [pair[0] for pair in ranked]

    if sort == 'price_asc':
        books.sort(key=lambda b: (b.mrp, b.id))
    elif sort == 'price_desc':
        books.sort(key=lambda b: (-b.mrp, b.id))
    elif not trimmed:
        books.sort(key=lambda b: -b.id)

    return books[:limit] if limit else books


def _score_entity_match(name_bn: str, name_en: str, slug: str, raw_query: str) -> int:
    q = normalize_text(raw_query)
    if not q:
        return 0
    q_ph = normalize_latin_phonetic(q)
    q_sk = consonant_skeleton(q)

    bn = normalize_text(name_bn)
    score = 0
    if bn == q:
        score = max(score, 120)
    elif bn.startswith(q):
        score = max(score, 95)
    elif q in bn:
        score = max(score, 75)

    variants = []
    if name_en:
        variants.append(name_en)
    if slug:
        variants.append(slug.replace('-', ' '))
    if name_bn:
        variants.append(_bn_to_banglish(name_bn))

    for raw_v in variants:
        v = normalize_text(raw_v)
        v_ph = normalize_latin_phonetic(v)
        v_sk = consonant_skeleton(v)
        if v == q:
            score = max(score, 115)
        elif v.startswith(q):
            score = max(score, 90)
        elif q in v:
            score = max(score, 72)
        elif q_ph and v_ph.startswith(q_ph):
            score = max(score, 82)
        elif q_ph and q_ph in v_ph:
            score = max(score, 65)
        elif q_sk and len(q_sk) >= 3 and q_sk in v_sk:
            score = max(score, 55)

    if score == 0:
        tokens = [t for t in q.split(' ') if t]
        if tokens:
            hay_raw = ' '.join(normalize_text(x) for x in [name_bn, *variants] if x)
            hay_ph = normalize_latin_phonetic(hay_raw)
            hay_sk = consonant_skeleton(hay_raw)
            hay_words = [w for w in hay_ph.split(' ') if w]
            matched = 0
            for tok in tokens:
                t_ph = normalize_latin_phonetic(tok)
                t_sk = consonant_skeleton(tok)
                if tok in hay_raw or (t_ph and t_ph in hay_ph) or (t_sk and len(t_sk) >= 3 and t_sk in hay_sk):
                    matched += 1
                elif t_ph and len(t_ph) >= 4 and any(len(w) >= 4 and bounded_edit_distance(t_ph, w) <= 1 for w in hay_words):
                    matched += 1
            if matched == len(tokens):
                score = 45

    return score


def search_authors(query: str, limit: int = 3) -> List[Author]:
    trimmed = (query or '').strip()
    if not trimmed:
        return []
    ranked = []
    for author in Author.objects.annotate(_books_count=Count('books')).all():
        s = _score_entity_match(author.name_bn, author.name_en, author.slug, trimmed)
        if s > 0:
            ranked.append((s, author._books_count, author))
    ranked.sort(key=lambda item: (-item[0], -item[1], item[2].id))
    return [item[2] for item in ranked[:limit]]


def search_publishers(query: str, limit: int = 3) -> List[Publisher]:
    trimmed = (query or '').strip()
    if not trimmed:
        return []
    ranked = []
    for pub in Publisher.objects.annotate(_books_count=Count('books')).all():
        s = _score_entity_match(pub.name_bn, pub.name_en, pub.slug, trimmed)
        if s > 0:
            ranked.append((s, pub._books_count, pub))
    ranked.sort(key=lambda item: (-item[0], -item[1], item[2].id))
    return [item[2] for item in ranked[:limit]]


def search_categories(query: str, limit: int = 2) -> List[Category]:
    trimmed = (query or '').strip()
    if not trimmed:
        return []
    ranked = []
    for cat in Category.objects.annotate(_books_count=Count('books')).all():
        s = _score_entity_match(cat.name_bn, cat.name_en, cat.slug, trimmed)
        if s > 0:
            ranked.append((s, cat._books_count, cat))
    ranked.sort(key=lambda item: (-item[0], -item[1], item[2].id))
    return [item[2] for item in ranked[:limit]]
