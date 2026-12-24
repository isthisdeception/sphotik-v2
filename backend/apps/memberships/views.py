"""
SPHOTIK (স্ফটিক) — Dual-Path Membership Application Views (/membership/)
Enforces mandatory login gate, book-contribution repeatable rows with Pillow photo
processing, development fund ৳300–৳3,000 range, and non-refundable consent.
"""

import re

from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import redirect, render

from apps.accounts.models import User, normalize_bd_phone
from apps.core.constants import BANGLADESH_DISTRICTS, PAYMENT_METHODS
from apps.core.images import process_book_photo
from apps.memberships.models import ApplicationBookItem, MembershipApplication

_BN_TO_EN = str.maketrans('০১২৩৪৫৬৭৮৯', '0123456789')
FUND_PRESETS = (300, 500, 1000, 1500, 2000, 3000)


def _parse_int(raw: str) -> int:
    digits = re.sub(r'[^0-9]', '', str(raw or '').translate(_BN_TO_EN))
    return int(digits) if digits else 0


def membership_view(request):
    mode = request.GET.get('mode') or request.POST.get('path') or 'donate'
    if mode not in ('donate', 'fund'):
        mode = 'donate'

    pending_app = None
    if request.user.is_authenticated and not request.user.is_active_member:
        pending_app = (
            MembershipApplication.objects.filter(
                user=request.user,
                status=MembershipApplication.Status.PENDING,
            )
            .prefetch_related('book_items')
            .first()
        )

    donate_error = ''
    fund_error = ''

    if request.method == 'POST':
        if not request.user.is_authenticated:
            messages.warning(request, 'সদস্যপদের আবেদন করতে হলে আগে লগইন করতে হবে।')
            return redirect(f'/login/?next=/membership/?mode={mode}')

        if request.user.is_active_member:
            messages.info(request, 'আপনি ইতিমধ্যেই স্ফটিক-এর সক্রিয় সদস্য।')
            return redirect('memberships:membership')

        if pending_app:
            messages.info(request, 'আপনার একটি আবেদন ইতিমধ্যেই যাচাইকরণ অপেক্ষমাণ রয়েছে।')
            return redirect('memberships:membership')

        path = request.POST.get('path', '')
        if path == MembershipApplication.Path.DONATE:
            donate_error, created_app = _handle_donate_submission(request)
            if created_app:
                messages.success(request, 'আপনার বই প্রদানের আবেদনটি গৃহীত হয়েছে।')
                return redirect('memberships:membership')
            mode = 'donate'
        elif path == MembershipApplication.Path.FUND:
            fund_error, created_app = _handle_fund_submission(request)
            if created_app:
                messages.success(request, 'আপনার উন্নয়ন তহবিল আবেদনটি যাচাইয়ের জন্য জমা হয়েছে।')
                return redirect('memberships:membership')
            mode = 'fund'

    return render(request, 'memberships/membership.html', {
        'selected_mode': mode,
        'pending_app': pending_app,
        'districts': BANGLADESH_DISTRICTS,
        'payment_methods': PAYMENT_METHODS,
        'fund_presets': FUND_PRESETS,
        'donate_error': donate_error,
        'fund_error': fund_error,
    })


def _handle_donate_submission(request):
    full_name = (request.POST.get('full_name_bn') or '').strip()
    phone = (request.POST.get('phone') or '').strip()
    district = (request.POST.get('district_bn') or 'ঢাকা').strip()
    address = (request.POST.get('address_bn') or '').strip()
    handover = request.POST.get('handover_method') or MembershipApplication.HandoverMethod.COURIER
    agreed = request.POST.get('non_refundable_accepted') in ('on', 'true', '1')

    if handover not in (
        MembershipApplication.HandoverMethod.COURIER,
        MembershipApplication.HandoverMethod.DHAKA_PICKUP,
    ):
        handover = MembershipApplication.HandoverMethod.COURIER

    if not full_name or not phone or not address:
        return 'অনুগ্রহ করে নাম, মোবাইল নম্বর এবং সম্পূর্ণ ঠিকানা পূরণ করুন।', None

    if not agreed:
        return 'আবেদন জমা দিতে অফেরতযোগ্য নীতিমালায় সম্মতি দিন।', None

    row_indices = request.POST.getlist('book_row_index[]')
    titles = request.POST.getlist('book_title[]')
    authors = request.POST.getlist('book_author[]')
    mrps = request.POST.getlist('book_mrp[]')
    conditions = request.POST.getlist('book_condition[]')

    if not titles:
        return 'অনুগ্রহ করে কমপক্ষে ১টি বইয়ের তথ্য যোগ করুন।', None

    valid_conditions = {c[0] for c in ApplicationBookItem.Condition.choices}
    parsed_books = []
    for i in range(len(titles)):
        title = (titles[i] or '').strip()
        author = (authors[i] if i < len(authors) else '').strip()
        mrp = _parse_int(mrps[i] if i < len(mrps) else '')
        cond = conditions[i] if i < len(conditions) and conditions[i] in valid_conditions else ApplicationBookItem.Condition.GOOD

        if not title or not author or mrp <= 0:
            return 'প্রতিটি বইয়ের নাম, লেখক এবং সঠিক মূল্য (৳) লিখুন।', None

        row_key = row_indices[i] if i < len(row_indices) else str(i)
        raw_photo = request.FILES.get(f'book_photo_{row_key}')
        processed_photo = None
        if raw_photo:
            try:
                processed_photo = process_book_photo(raw_photo)
            except ValidationError as exc:
                return exc.messages[0], None

        parsed_books.append({
            'title_bn': title,
            'author_bn': author,
            'mrp': mrp,
            'condition_bn': cond,
            'photo': processed_photo,
        })

    total_value = sum(b['mrp'] for b in parsed_books)

    with transaction.atomic():
        app = MembershipApplication.objects.create(
            user=request.user,
            path=MembershipApplication.Path.DONATE,
            status=MembershipApplication.Status.PENDING,
            full_name_bn=full_name,
            phone=normalize_bd_phone(phone) or phone,
            district_bn=district if district in BANGLADESH_DISTRICTS else 'ঢাকা',
            address_bn=address,
            handover_method=handover,
            estimated_value_bdt=total_value,
            non_refundable_accepted=True,
        )
        for item in parsed_books:
            book_item = ApplicationBookItem(
                application=app,
                title_bn=item['title_bn'],
                author_bn=item['author_bn'],
                mrp=item['mrp'],
                condition_bn=item['condition_bn'],
            )
            if item['photo']:
                book_item.photo.save(item['photo'].name, item['photo'], save=False)
            book_item.save()

        user = request.user
        user.membership_status = User.MembershipStatus.PENDING
        user.membership_path = User.MembershipPath.DONATE
        if not user.full_name_bn:
            user.full_name_bn = full_name
        user.district_bn = app.district_bn
        user.save(update_fields=['membership_status', 'membership_path', 'full_name_bn', 'district_bn'])

    return '', app


def _handle_fund_submission(request):
    min_fund = settings.SPHOTIK_RULES.get('MIN_FUND_BDT', 300)
    max_fund = settings.SPHOTIK_RULES.get('MAX_FUND_BDT', 3000)

    amount = _parse_int(request.POST.get('fund_amount_bdt', ''))
    payment_method = (request.POST.get('payment_method') or 'bkash').strip()
    sender_phone = (request.POST.get('sender_phone') or '').strip()
    trx_id = (request.POST.get('transaction_id') or '').strip().upper()
    agreed = request.POST.get('non_refundable_accepted') in ('on', 'true', '1')

    if amount < min_fund or amount > max_fund:
        return 'অবদানের পরিমাণ অবশ্যই ৳৩০০ থেকে ৳৩,০০০-এর মধ্যে হতে হবে।', None

    valid_methods = {m['id'] for m in PAYMENT_METHODS}
    if payment_method not in valid_methods:
        payment_method = 'bkash'

    if not sender_phone or not trx_id:
        return 'অনুগ্রহ করে প্রেরকের মোবাইল নম্বর এবং Transaction ID লিখুন।', None

    if not agreed:
        return 'আবেদন জমা দিতে অফেরতযোগ্য নীতিমালায় সম্মতি দিন।', None

    with transaction.atomic():
        app = MembershipApplication.objects.create(
            user=request.user,
            path=MembershipApplication.Path.FUND,
            status=MembershipApplication.Status.PENDING,
            full_name_bn=request.user.full_name_bn,
            phone=request.user.phone or normalize_bd_phone(sender_phone) or sender_phone,
            district_bn=request.user.district_bn or 'ঢাকা',
            fund_amount_bdt=amount,
            payment_method=payment_method,
            sender_phone=normalize_bd_phone(sender_phone) or sender_phone,
            transaction_id=trx_id,
            non_refundable_accepted=True,
        )
        user = request.user
        user.membership_status = User.MembershipStatus.PENDING
        user.membership_path = User.MembershipPath.FUND
        user.save(update_fields=['membership_status', 'membership_path'])

    return '', app
