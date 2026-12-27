"""
SPHOTIK (স্ফটিক) — Bilingual English (বাংলা) Django Admin Mixins & Filters
Keeps the public site 100% pure Bangla while displaying every Django Admin
dropdown, filter, and table column in clean English (বাংলা) format.
"""

from django.contrib import admin

BILINGUAL_CHOICE_LABELS = {
    # Accounts
    'membership_status': {
        'none': 'Not a Member (সদস্য নন)',
        'pending': 'Pending Verification (যাচাইকরণ অপেক্ষমাণ)',
        'active': 'Active Member (সক্রিয় সদস্য)',
        'expired': 'Expired (মেয়াদোত্তীর্ণ)',
    },
    'membership_path': {
        '': '—',
        'donate': 'Book Donation (বই প্রদান)',
        'fund': 'Development Fund (উন্নয়ন তহবিল)',
    },
    'auth_provider': {
        'manual': 'Manual (ইমেইল/ফোন)',
        'google': 'Google OAuth (গুগল)',
        'both': 'Manual + Google (উভয়)',
    },
    # Memberships
    'path': {
        'donate': 'Book Donation (বই ডোনেশনের মাধ্যমে)',
        'fund': 'Money / Fund (টাকা দিয়ে)',
    },
    'book_donation_status': {
        '': '—',
        'already_donated': 'Already Donated Books (ইতিমধ্যে বই ডোনেট করেছি)',
        'want_to_donate': 'Want to Donate Books (বই ডোনেট করতে চাই)',
    },
    'handover_method': {
        '': '—',
        'courier': 'Courier (কুরিয়ারে পাঠাব)',
        'dhaka_pickup': 'Dhaka Pickup (ঢাকায় পিকআপ)',
    },
    # Circulation / Orders
    'courier_zone': {
        'dhaka_inside': 'Inside Dhaka — ৳150 (ঢাকার ভেতরে)',
        'dhaka_outside': 'Outside Dhaka — ৳230 (ঢাকার বাইরে)',
    },
    'payment_method': {
        'cod': 'Cash on Delivery (ক্যাশ অন ডেলিভারি)',
        'mfs': 'Advance Mobile Banking (অগ্রিম মোবাইল ব্যাংকিং)',
    },
    'requested_extra_days': {
        7: '7 Days (7 দিন)',
        15: '15 Days (15 দিন)',
    },
    # Book condition & cover palette
    'condition_bn': {
        'নতুনের মতো': 'Like New (নতুনের মতো)',
        'ভালো': 'Good (ভালো)',
        'পড়ার যোগ্য': 'Readable (পড়ার যোগ্য)',
    },
    'cover_palette': {
        'cover-forest': 'Deep Forest Green (গভীর বনসবুজ)',
        'cover-terracotta': 'Terracotta (পোড়ামাটি)',
        'cover-indigo': 'Slate Indigo (নীলচে স্লেট)',
        'cover-ochre': 'Ochre (গেরুয়া)',
        'cover-slate': 'Ash Green (ছাই-সবুজ)',
        'cover-plum': 'Deep Plum (গাঢ় জাম)',
        'cover-parchment': 'Old Parchment (পুরোনো কাগজ)',
        'cover-charcoal': 'Charcoal (কাঠকয়লা)',
    },
}

MODEL_STATUS_LABELS = {
    'MembershipApplication': {
        'pending': 'Pending Verification (যাচাইকরণ অপেক্ষমাণ)',
        'approved': 'Approved (অনুমোদিত)',
        'rejected': 'Rejected (বাতিল)',
    },
    'LoanOrder': {
        'received': '1 · Order Confirmed (অর্ডার গৃহীত হয়েছে)',
        'dispatched': '2 · Dispatched (বই পাঠানো হয়েছে)',
        'delivered': '3 · Delivered / Reading (আপনার হাতে আছে)',
        'return_requested': '4 · Return Requested (ফেরত অনুরোধ গৃহীত)',
        'return_courier_assigned': '5 · Return Courier Set (ফেরত কুরিয়ার নির্ধারিত)',
        'completed': '6 · Returned to Library (লাইব্রেরিতে ফেরত সম্পন্ন)',
    },
    'ReturnPickupRequest': {
        'requested': 'Requested (পিকআপ অনুরোধ গৃহীত)',
        'scheduled': 'Courier Scheduled (কুরিয়ার নির্ধারিত)',
        'picked_up': 'Picked Up (বই সংগ্রহ সম্পন্ন)',
    },
    'LoanRenewalRequest': {
        'pending': 'Pending (পর্যালোচনাধীন)',
        'approved': 'Approved (অনুমোদিত)',
        'rejected': 'Rejected (বাতিল)',
    },
    'BookRequest': {
        'received': 'Received (অনুরোধ গৃহীত)',
        'listed': 'Listed (তালিকাভুক্ত)',
        'added': 'Added to Library (লাইব্রেরিতে যুক্ত হয়েছে)',
    },
}


def get_bilingual_choice_map(model_name: str, field_name: str) -> dict:
    if field_name == 'status' and model_name in MODEL_STATUS_LABELS:
        return MODEL_STATUS_LABELS[model_name]
    return BILINGUAL_CHOICE_LABELS.get(field_name, {})


def bilingual_label(model_name: str, field_name: str, value, fallback: str = '—') -> str:
    cmap = get_bilingual_choice_map(model_name, field_name)
    if value in cmap:
        return cmap[value]
    return str(value) if value not in (None, '') else fallback


class BilingualChoicesAdminMixin:
    """Mixin for ModelAdmin and InlineModelAdmin to render English (বাংলা) choices."""

    def formfield_for_choice_field(self, db_field, request, **kwargs):
        model_name = self.model.__name__
        cmap = get_bilingual_choice_map(model_name, db_field.name)
        if cmap and db_field.choices:
            kwargs['choices'] = [
                (val, cmap.get(val, label))
                for val, label in db_field.choices
            ]
        return super().formfield_for_choice_field(db_field, request, **kwargs)


def make_bilingual_filter(field_name: str, title: str, model_name: str = ''):
    """Create a SimpleListFilter using English (বাংলা) lookup labels."""
    cmap = get_bilingual_choice_map(model_name, field_name)
    lookup_items = [(k, v) for k, v in cmap.items() if k != '']

    class _BilingualListFilter(admin.SimpleListFilter):
        parameter_name = field_name

        def lookups(self, request, model_admin):
            return lookup_items

        def queryset(self, request, queryset):
            if self.value() is not None:
                return queryset.filter(**{field_name: self.value()})
            return queryset

    _BilingualListFilter.title = title
    _BilingualListFilter.__name__ = f'Bilingual_{model_name}_{field_name}_Filter'
    return _BilingualListFilter
