"""
SPHOTIK (স্ফটিক) — CSRF-Protected Unified Cart JSON API (/api/cart/...)
"""

import json

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from apps.accounts.models import DeliveryAddress
from apps.circulation.models import (
    CartBorrowItem,
    CartBuyItem,
    LoanOrder,
    LoanRenewalRequest,
    ReturnPickupRequest,
)
from apps.circulation.services import place_order
from apps.circulation.validators import (
    get_active_loan_summary,
    get_borrow_metrics,
    get_or_create_cart,
    validate_add_borrow,
    validate_add_buy,
)
from apps.core.constants import BANGLADESH_DISTRICTS, BANGLADESH_DIVISIONS
from apps.core.models import get_active_payment_methods, get_effective_rules, is_book_purchase_enabled
from apps.core.templatetags.sphotik_tags import format_bdt, to_bn
from apps.library.models import Book

GUEST_BUY_CART_SESSION_KEY = 'guest_buy_cart'
GUEST_ORDER_CODES_SESSION_KEY = 'guest_order_codes'


def _parse_body(request) -> dict:
    if request.content_type and 'application/json' in request.content_type:
        try:
            return json.loads(request.body.decode('utf-8') or '{}')
        except (ValueError, UnicodeDecodeError):
            return {}
    return request.POST.dict()


def _get_guest_buy_map(request) -> dict:
    raw = request.session.get(GUEST_BUY_CART_SESSION_KEY) or {}
    clean = {}
    for k, v in raw.items():
        try:
            bid = int(k)
            qty = max(1, min(5, int(v)))
            clean[bid] = qty
        except (ValueError, TypeError):
            continue
    return clean


def _save_guest_buy_map(request, mapping: dict) -> None:
    if mapping:
        request.session[GUEST_BUY_CART_SESSION_KEY] = {str(k): int(v) for k, v in mapping.items() if int(v) > 0}
    else:
        request.session.pop(GUEST_BUY_CART_SESSION_KEY, None)
    request.session.modified = True


def _get_guest_buy_entries(request):
    """Return list of (Book, qty) for active buyable books in the guest session cart."""
    mapping = _get_guest_buy_map(request)
    if not mapping:
        return []
    books_by_id = {
        b.id: b
        for b in Book.objects.filter(id__in=list(mapping.keys()), can_buy_new=True).select_related('category')
    }
    entries = []
    for bid, qty in mapping.items():
        book = books_by_id.get(bid)
        if book:
            entries.append((book, qty))
    return entries


def _merge_guest_buy_cart_into_user(request) -> None:
    """If an authenticated user had guest buy items in session before logging in, merge them into DB Cart."""
    if not request.user.is_authenticated:
        return
    mapping = _get_guest_buy_map(request)
    if not mapping:
        return
    cart = get_or_create_cart(request.user)
    books_by_id = {
        b.id: b
        for b in Book.objects.filter(id__in=list(mapping.keys()), can_buy_new=True)
    }
    for bid, qty in mapping.items():
        book = books_by_id.get(bid)
        if not book:
            continue
        item, created = CartBuyItem.objects.get_or_create(cart=cart, book=book, defaults={'quantity': qty})
        if not created:
            item.quantity = min(5, item.quantity + qty)
            item.save(update_fields=['quantity'])
    request.session.pop(GUEST_BUY_CART_SESSION_KEY, None)
    request.session.modified = True


def _serialize_buy_tuple(book: Book, qty: int) -> dict:
    subtotal = book.sale_price * qty
    return {
        'book_id': book.id,
        'slug': book.slug,
        'title_bn': book.title_bn,
        'author_bn': book.author_bn,
        'mrp': book.mrp,
        'mrp_bn': format_bdt(book.mrp),
        'sale_price': book.sale_price,
        'sale_price_bn': format_bdt(book.sale_price),
        'quantity': qty,
        'quantity_bn': to_bn(qty),
        'subtotal': subtotal,
        'subtotal_bn': format_bdt(subtotal),
        'cover_palette': book.cover_palette,
        'cover_url': book.get_cover_url(),
        'url': reverse('library:book_detail', kwargs={'slug': book.slug}),
    }


def serialize_cart(request) -> dict:
    rules = get_effective_rules()
    purchase_enabled = bool(rules.get('BOOK_PURCHASE_ENABLED', True))
    user = getattr(request, 'user', None)

    if not user or not user.is_authenticated:
        guest_entries = _get_guest_buy_entries(request) if purchase_enabled else []
        buy_items = [_serialize_buy_tuple(book, qty) for book, qty in guest_entries]
        total_count = sum(i['quantity'] for i in buy_items)
        buy_subtotal = sum(i['subtotal'] for i in buy_items)
        return {
            'authenticated': False,
            'is_active_member': False,
            'book_purchase_enabled': purchase_enabled,
            'total_count': total_count,
            'total_count_bn': to_bn(total_count),
            'borrow_items': [],
            'buy_items': buy_items,
            'has_borrow': False,
            'is_buy_only': len(buy_items) > 0,
            'metrics': None,
            'needs_borrow_notice': False,
            'can_checkout': len(buy_items) > 0,
            'service_fee_bdt': 0,
            'service_fee_bn': '৳0',
            'buy_subtotal_bdt': buy_subtotal,
            'buy_subtotal_bn': format_bdt(buy_subtotal),
            'pre_courier_total_bdt': buy_subtotal,
            'pre_courier_total_bn': format_bdt(buy_subtotal),
        }

    _merge_guest_buy_cart_into_user(request)
    cart = get_or_create_cart(user)
    borrow_qs = list(cart.borrow_items.select_related('book', 'book__category').all())
    buy_qs = list(cart.buy_items.select_related('book', 'book__category').all()) if purchase_enabled else []
    metrics = get_borrow_metrics(user, cart) if user.is_active_member else None

    borrow_items = [
        {
            'book_id': item.book_id,
            'slug': item.book.slug,
            'title_bn': item.book.title_bn,
            'author_bn': item.book.author_bn,
            'mrp': item.book.mrp,
            'mrp_bn': format_bdt(item.book.mrp),
            'cover_palette': item.book.cover_palette,
            'cover_url': item.book.get_cover_url(),
            'url': reverse('library:book_detail', kwargs={'slug': item.book.slug}),
        }
        for item in borrow_qs
    ]

    buy_items = [_serialize_buy_tuple(item.book, item.quantity) for item in buy_qs]

    has_borrow = len(borrow_items) > 0
    is_buy_only = len(buy_items) > 0 and not has_borrow
    total_count = len(borrow_items) + sum(i['quantity'] for i in buy_items)
    service_fee = rules['SERVICE_FEE_BDT'] if has_borrow else 0
    buy_subtotal = sum(i['subtotal'] for i in buy_items)
    pre_courier_total = service_fee + buy_subtotal

    blocked_by_active_loan = bool(has_borrow and metrics and metrics['has_active_loan'])
    can_checkout = (
        total_count > 0
        and not blocked_by_active_loan
        and (not has_borrow or user.is_active_member)
    )

    return {
        'authenticated': True,
        'is_active_member': user.is_active_member,
        'book_purchase_enabled': purchase_enabled,
        'total_count': total_count,
        'total_count_bn': to_bn(total_count),
        'borrow_items': borrow_items,
        'buy_items': buy_items,
        'has_borrow': has_borrow,
        'is_buy_only': is_buy_only,
        'metrics': (
            {
                'combined_count': metrics['combined_count'],
                'combined_count_bn': to_bn(metrics['combined_count']),
                'max_books': metrics['max_books'],
                'max_books_bn': to_bn(metrics['max_books']),
                'combined_mrp': metrics['combined_mrp'],
                'combined_mrp_bn': format_bdt(metrics['combined_mrp']),
                'limit_bdt': metrics['limit_bdt'],
                'limit_bdt_bn': format_bdt(metrics['limit_bdt']),
                'has_active_loan': metrics['has_active_loan'],
            }
            if metrics
            else None
        ),
        'needs_borrow_notice': False,
        'can_checkout': can_checkout,
        'service_fee_bdt': service_fee,
        'service_fee_bn': format_bdt(service_fee),
        'buy_subtotal_bdt': buy_subtotal,
        'buy_subtotal_bn': format_bdt(buy_subtotal),
        'pre_courier_total_bdt': pre_courier_total,
        'pre_courier_total_bn': format_bdt(pre_courier_total),
    }


@require_GET
def api_cart_get(request):
    return JsonResponse({'ok': True, 'cart': serialize_cart(request)})


@require_POST
def api_cart_borrow_add(request):
    body = _parse_body(request)
    book_id = body.get('book_id')
    book = get_object_or_404(Book, pk=book_id)

    check = validate_add_borrow(request.user, book)
    if not check.ok:
        status = 401 if check.code == 'LOGIN_REQUIRED' else 400
        return JsonResponse(
            {'ok': False, 'code': check.code, 'message_bn': check.message_bn, 'cart': serialize_cart(request)},
            status=status,
        )

    cart = get_or_create_cart(request.user)
    CartBorrowItem.objects.create(cart=cart, book=book)
    return JsonResponse({
        'ok': True,
        'code': 'ADDED',
        'message_bn': 'বইটি আপনার ধারের তালিকায় যোগ হয়েছে।',
        'cart': serialize_cart(request),
    })


@require_POST
def api_cart_borrow_remove(request):
    if not request.user.is_authenticated:
        return JsonResponse({'ok': False, 'message_bn': 'আগে লগইন করুন।'}, status=401)

    body = _parse_body(request)
    book_id = body.get('book_id')
    cart = get_or_create_cart(request.user)
    CartBorrowItem.objects.filter(cart=cart, book_id=book_id).delete()
    return JsonResponse({
        'ok': True,
        'message_bn': 'ধারের তালিকা থেকে বইটি সরানো হয়েছে।',
        'cart': serialize_cart(request),
    })


@require_POST
def api_cart_buy_add(request):
    body = _parse_body(request)
    book_id = body.get('book_id')
    try:
        qty = max(1, min(5, int(body.get('quantity', 1))))
    except (ValueError, TypeError):
        qty = 1

    book = get_object_or_404(Book, pk=book_id)
    check = validate_add_buy(request.user, book)
    if not check.ok:
        return JsonResponse(
            {'ok': False, 'code': check.code, 'message_bn': check.message_bn, 'cart': serialize_cart(request)},
            status=400,
        )

    has_borrow_in_cart = False
    if request.user.is_authenticated:
        _merge_guest_buy_cart_into_user(request)
        cart = get_or_create_cart(request.user)
        item, created = CartBuyItem.objects.get_or_create(cart=cart, book=book, defaults={'quantity': qty})
        if not created:
            item.quantity = min(5, item.quantity + qty)
            item.save(update_fields=['quantity'])
        has_borrow_in_cart = cart.borrow_items.exists()
    else:
        mapping = _get_guest_buy_map(request)
        mapping[book.id] = min(5, mapping.get(book.id, 0) + qty)
        _save_guest_buy_map(request, mapping)

    msg = (
        'নতুন কপি কার্টে যোগ হয়েছে (ধারের সাথে অতিরিক্ত ডেলিভারি চার্জ ৳0)।'
        if has_borrow_in_cart
        else 'নতুন কপি কার্টে যোগ হয়েছে।'
    )
    return JsonResponse({
        'ok': True,
        'code': 'ADDED',
        'message_bn': msg,
        'cart': serialize_cart(request),
    })


@require_POST
def api_cart_buy_update(request):
    if not is_book_purchase_enabled():
        return JsonResponse(
            {'ok': False, 'message_bn': 'নতুন বই কেনার সার্ভিসটি বর্তমানে সাময়িকভাবে বন্ধ আছে।', 'cart': serialize_cart(request)},
            status=400,
        )

    body = _parse_body(request)
    book_id = body.get('book_id')
    try:
        book_id_int = int(book_id)
        delta = int(body.get('delta', 0))
    except (ValueError, TypeError):
        return JsonResponse({'ok': True, 'cart': serialize_cart(request)})

    if request.user.is_authenticated:
        _merge_guest_buy_cart_into_user(request)
        cart = get_or_create_cart(request.user)
        item = CartBuyItem.objects.filter(cart=cart, book_id=book_id_int).first()
        if item:
            new_qty = item.quantity + delta
            if new_qty <= 0:
                item.delete()
            else:
                item.quantity = min(5, new_qty)
                item.save(update_fields=['quantity'])
    else:
        mapping = _get_guest_buy_map(request)
        if book_id_int in mapping:
            new_qty = mapping[book_id_int] + delta
            if new_qty <= 0:
                mapping.pop(book_id_int, None)
            else:
                mapping[book_id_int] = min(5, new_qty)
            _save_guest_buy_map(request, mapping)

    return JsonResponse({'ok': True, 'cart': serialize_cart(request)})


@require_POST
def api_cart_buy_remove(request):
    body = _parse_body(request)
    book_id = body.get('book_id')
    try:
        book_id_int = int(book_id)
    except (ValueError, TypeError):
        book_id_int = None

    if request.user.is_authenticated:
        _merge_guest_buy_cart_into_user(request)
        cart = get_or_create_cart(request.user)
        if book_id_int is not None:
            CartBuyItem.objects.filter(cart=cart, book_id=book_id_int).delete()
    else:
        mapping = _get_guest_buy_map(request)
        if book_id_int is not None and book_id_int in mapping:
            mapping.pop(book_id_int, None)
            _save_guest_buy_map(request, mapping)

    return JsonResponse({
        'ok': True,
        'message_bn': 'নতুন কপি কার্ট থেকে সরানো হয়েছে।',
        'cart': serialize_cart(request),
    })


def checkout_view(request):
    """Single-page checkout for active members (loan / loan+buy / buy) and guests/non-members (buy-only)."""
    rules = get_effective_rules()
    purchase_enabled = bool(rules.get('BOOK_PURCHASE_ENABLED', True))
    is_authenticated = request.user.is_authenticated
    is_active_member = bool(is_authenticated and request.user.is_active_member)

    borrow_items = []
    buy_items = []
    guest_buy_entries = []

    if is_authenticated:
        _merge_guest_buy_cart_into_user(request)
        cart = get_or_create_cart(request.user)
        borrow_items = list(cart.borrow_items.select_related('book').all())
        if purchase_enabled:
            buy_items = [
                {'book': item.book, 'quantity': item.quantity, 'subtotal': item.subtotal}
                for item in cart.buy_items.select_related('book').all()
            ]
    else:
        if purchase_enabled:
            guest_buy_entries = _get_guest_buy_entries(request)
            buy_items = [
                {'book': book, 'quantity': qty, 'subtotal': book.sale_price * qty}
                for book, qty in guest_buy_entries
            ]

    if not borrow_items and not buy_items:
        return render(request, 'circulation/checkout.html', {'gate': 'empty'})

    if borrow_items and not is_active_member:
        gate = 'pending' if (is_authenticated and request.user.membership_status == 'pending') else 'inactive'
        return render(request, 'circulation/checkout.html', {'gate': gate})

    addresses = list(DeliveryAddress.objects.filter(user=request.user)) if is_authenticated else []
    default_addr = next((a for a in addresses if a.is_default), addresses[0] if addresses else None)
    default_zone = (
        LoanOrder.CourierZone.DHAKA_INSIDE
        if (not default_addr or default_addr.district_bn == 'ঢাকা')
        else LoanOrder.CourierZone.DHAKA_OUTSIDE
    )

    checkout_error = ''
    form_values = {
        'delivery_name_bn': (request.user.full_name_bn if is_authenticated else ''),
        'phone': (request.user.phone if is_authenticated else ''),
        'whatsapp': (request.user.phone if is_authenticated else ''),
        'email': (request.user.email if is_authenticated else ''),
        'division_bn': 'ঢাকা',
        'district_bn': 'ঢাকা',
        'area_bn': '',
        'address_line_bn': '',
    }

    if request.method == 'POST':
        form_values = {
            'delivery_name_bn': (request.POST.get('delivery_name_bn') or '').strip(),
            'phone': (request.POST.get('phone') or '').strip(),
            'whatsapp': (request.POST.get('whatsapp') or '').strip(),
            'email': (request.POST.get('email') or '').strip(),
            'division_bn': (request.POST.get('division_bn') or 'ঢাকা').strip(),
            'district_bn': (request.POST.get('district_bn') or 'ঢাকা').strip(),
            'area_bn': (request.POST.get('area_bn') or '').strip(),
            'address_line_bn': (request.POST.get('address_line_bn') or '').strip(),
        }
        payload = {
            'use_new_address': request.POST.get('use_new_address') == '1' or not addresses,
            'saved_address_id': request.POST.get('saved_address_id'),
            'delivery_name_bn': form_values['delivery_name_bn'],
            'division_bn': form_values['division_bn'],
            'district_bn': form_values['district_bn'],
            'area_bn': form_values['area_bn'],
            'address_line_bn': form_values['address_line_bn'],
            'phone': form_values['phone'],
            'whatsapp': form_values['whatsapp'],
            'email': form_values['email'],
            'save_new_address': request.POST.get('save_new_address') in ('on', '1', 'true'),
            'courier_zone': request.POST.get('courier_zone'),
            'payment_method': request.POST.get('payment_method'),
            'mfs_provider': request.POST.get('mfs_provider'),
            'mfs_sender_phone': request.POST.get('mfs_sender_phone'),
            'mfs_trx_id': request.POST.get('mfs_trx_id'),
        }
        try:
            order = place_order(
                request.user if is_authenticated else None,
                payload,
                guest_buy_entries=guest_buy_entries if not is_authenticated else None,
            )
            if not is_authenticated:
                _save_guest_buy_map(request, {})
            codes = list(request.session.get(GUEST_ORDER_CODES_SESSION_KEY) or [])
            if order.order_code not in codes:
                codes.append(order.order_code)
                request.session[GUEST_ORDER_CODES_SESSION_KEY] = codes[-20:]
                request.session.modified = True
            messages.success(request, 'আপনার অর্ডারটি নিশ্চিত হয়েছে!')
            return redirect('circulation:checkout_success', order_code=order.order_code)
        except ValidationError as exc:
            checkout_error = exc.messages[0]

    has_borrow = len(borrow_items) > 0
    is_outside = default_zone == LoanOrder.CourierZone.DHAKA_OUTSIDE
    if has_borrow:
        service_fee = rules['SERVICE_FEE_BDT']
        courier_fee = rules['COURIER_DHAKA_OUTSIDE_BDT'] if is_outside else rules['COURIER_DHAKA_INSIDE_BDT']
    else:
        service_fee = 0
        courier_fee = rules['COURIER_DHAKA_OUTSIDE_SEND_BDT'] if is_outside else rules['COURIER_DHAKA_INSIDE_SEND_BDT']
    buy_subtotal = sum(i['subtotal'] for i in buy_items)

    return render(request, 'circulation/checkout.html', {
        'gate': None,
        'borrow_items': borrow_items,
        'buy_items': buy_items,
        'has_borrow': has_borrow,
        'is_guest_checkout': not is_authenticated,
        'is_active_member': is_active_member,
        'addresses': addresses,
        'default_addr': default_addr,
        'default_zone': default_zone,
        'form_values': form_values,
        'divisions': BANGLADESH_DIVISIONS,
        'districts': BANGLADESH_DISTRICTS,
        'payment_methods': get_active_payment_methods(),
        'service_fee': service_fee,
        'courier_fee': courier_fee,
        'buy_subtotal': buy_subtotal,
        'initial_total': service_fee + courier_fee + buy_subtotal,
        'checkout_error': checkout_error,
    })


def checkout_success_view(request, order_code):
    order = get_object_or_404(
        LoanOrder.objects.prefetch_related('borrowed_books', 'purchased_items'),
        order_code=order_code,
    )
    allowed_session_codes = request.session.get(GUEST_ORDER_CODES_SESSION_KEY) or []
    is_owner = request.user.is_authenticated and order.user_id == request.user.id
    is_session_holder = order.order_code in allowed_session_codes
    is_staff = request.user.is_authenticated and request.user.is_staff
    if not (is_owner or is_session_holder or is_staff):
        raise Http404('অর্ডারটি খুঁজে পাওয়া যায়নি।')
    return render(request, 'circulation/checkout_success.html', {'order': order})


@login_required
@require_POST
def request_return_pickup_view(request, order_code):
    order = get_object_or_404(LoanOrder, order_code=order_code, user=request.user)
    if order.status == LoanOrder.Status.COMPLETED:
        messages.info(request, 'এই অর্ডারটি ইতিমধ্যেই সম্পন্ন হয়েছে।')
        return redirect('accounts:profile')

    preferred_date = (request.POST.get('preferred_date') or '').strip()
    time_slot = (request.POST.get('time_slot_bn') or 'সকাল 10টা – দুপুর 2টা').strip()
    pickup_address = (request.POST.get('pickup_address_bn') or order.delivery_address_summary).strip()
    note = (request.POST.get('note_bn') or '').strip()

    if not preferred_date:
        messages.warning(request, 'অনুগ্রহ করে পছন্দের পিকআপ তারিখ নির্বাচন করুন।')
        return redirect('accounts:profile')

    ReturnPickupRequest.objects.update_or_create(
        order=order,
        defaults={
            'preferred_date': preferred_date,
            'time_slot_bn': time_slot,
            'pickup_address_bn': pickup_address,
            'note_bn': note,
            'status': ReturnPickupRequest.Status.REQUESTED,
        },
    )
    order.status = LoanOrder.Status.RETURN_REQUESTED
    order.return_requested_at = timezone.now()
    order.save(update_fields=['status', 'return_requested_at'])
    messages.success(request, 'ফেরত পিকআপ অনুরোধ গৃহীত হয়েছে — কুরিয়ার নির্ধারণ অপেক্ষমাণ।')
    return redirect('accounts:profile')


@login_required
@require_POST
def request_loan_renewal_view(request, order_code):
    order = get_object_or_404(LoanOrder, order_code=order_code, user=request.user)
    if order.status == LoanOrder.Status.COMPLETED:
        messages.info(request, 'এই অর্ডারটি ইতিমধ্যেই সম্পন্ন হয়েছে।')
        return redirect('accounts:profile')

    try:
        extra_days = int(request.POST.get('requested_extra_days', 15))
    except (ValueError, TypeError):
        extra_days = 15
    if extra_days not in (7, 15):
        extra_days = 15

    note = (request.POST.get('note_bn') or '').strip()
    LoanRenewalRequest.objects.create(
        order=order,
        requested_extra_days=extra_days,
        note_bn=note,
        status=LoanRenewalRequest.Status.PENDING,
    )
    messages.success(
        request,
        f'সময় বাড়ানোর অনুরোধ ({to_bn(extra_days)} দিন) লাইব্রেরিতে পাঠানো হয়েছে।',
    )
    return redirect('accounts:profile')
