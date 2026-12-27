"""Global template context processor for SPHOTIK header, footer, and rules."""

from django.conf import settings


DEFAULT_NAV_CATEGORIES = [
    {'slug': 'uponyas', 'name_bn': 'উপন্যাস'},
    {'slug': 'probondho-dorshon', 'name_bn': 'প্রবন্ধ ও দর্শন'},
    {'slug': 'itihas-muktijuddho', 'name_bn': 'ইতিহাস ও মুক্তিযুদ্ধ'},
    {'slug': 'kobita', 'name_bn': 'কবিতা'},
    {'slug': 'onubad', 'name_bn': 'অনুবাদ সাহিত্য'},
    {'slug': 'attojiboni', 'name_bn': 'আত্মজীবনী'},
    {'slug': 'chotogolpo', 'name_bn': 'ছোটগল্প'},
    {'slug': 'biggan-chinta', 'name_bn': 'বিজ্ঞান ও চিন্তা'},
]


def _get_nav_categories():
    try:
        from apps.library.models import Category

        cats = list(Category.objects.values('slug', 'name_bn'))
        return cats if cats else DEFAULT_NAV_CATEGORIES
    except Exception:
        return DEFAULT_NAV_CATEGORIES


def _get_nav_cart_count(request) -> int:
    if not getattr(request, 'user', None) or not request.user.is_authenticated:
        return 0
    try:
        from apps.circulation.models import Cart

        cart = Cart.objects.filter(user=request.user).prefetch_related('buy_items').first()
        return cart.total_item_count if cart else 0
    except Exception:
        return 0


def sphotik_globals(request):
    """Provide brand links, live courier rules, nav categories, and cart count to base.html on every page."""
    from apps.core.models import get_delivery_fee_config, get_effective_rules

    return {
        'SPHOTIK_WHATSAPP_URL': f'https://wa.me/{settings.SPHOTIK_WHATSAPP_NUMBER}',
        'SPHOTIK_CONTACT_EMAIL': settings.SPHOTIK_CONTACT_EMAIL,
        'SPHOTIK_RULES': get_effective_rules(),
        'courier_config': get_delivery_fee_config(),
        'nav_categories': _get_nav_categories(),
        'nav_cart_count': _get_nav_cart_count(request),
    }
