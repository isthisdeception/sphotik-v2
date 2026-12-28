"""
SPHOTIK (স্ফটিক) — CSRF-Protected Unified Cart JSON API (/api/cart/...)
"""

import json

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import JsonResponse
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
from apps.core.models import get_active_payment_methods, get_effective_rules
from apps.core.templatetags.sphotik_tags import format_bdt, to_bn
from apps.library.models import Book


def _parse_body(request) -> dict:
    if request.content_type and 'application/json' in request.content_type:
        try:
            return json.loads(request.body.decode('utf-8') or '{}')
        except (ValueError, UnicodeDecodeError):
            return {}
    return request.POST.dict()


def serialize_cart(user) -> dict:
    rules = get_effective_rules()
    purchase_enabled = bool(rules.get('BOOK_PURCHASE_ENABLED', True))

    if not user or not user.is_authenticated:
        return {
            'authenticated': False,
            'is_active_member': False,
            'book_purchase_enabled': purchase_enabled,
            'total_count': 0,
            'total_count_bn': '0',
            'borrow_items': [],
            'buy_items': [],
            'metrics': None,
            'needs_borrow_notice': False,
            'can_checkout': False,
            'service_fee_bdt': 0,
            'service_fee_bn': '৳0',
            'buy_subtotal_bdt': 0,
            'buy_subtotal_bn': '৳0',
            'pre_courier_total_bdt': 0,
            'pre_courier_total_bn': '৳0',
        }

    cart = get_or_create_cart(user)
    borrow_qs = list(cart.borrow_items.select_related('book', 'book__category').all())
    buy_qs = list(cart.buy_items.select_related('book', 'book__category').all()) if purchase_enabled else []
    metrics = get_borrow_metrics(user, cart)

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

    buy_items = [
        {
            'book_id': item.book_id,
            'slug': item.book.slug,
            'title_bn': item.book.title_bn,
            'author_bn': item.book.author_bn,
            'mrp': item.book.mrp,
            'mrp_bn': format_bdt(item.book.mrp),
            'sale_price': item.book.sale_price,
            'sale_price_bn': format_bdt(item.book.sale_price),
            'quantity': item.quantity,
            'quantity_bn': to_bn(item.quantity),
            'subtotal': item.subtotal,
            'subtotal_bn': format_bdt(item.subtotal),
            'cover_palette': item.book.cover_palette,
            'cover_url': item.book.get_cover_url(),
            'url': reverse('library:book_detail', kwargs={'slug': item.book.slug}),
        }
        for item in buy_qs
    ]

    total_count = len(borrow_items) + sum(i['quantity'] for i in buy_items)
    service_fee = rules['SERVICE_FEE_BDT'] if len(borrow_items) > 0 else 0
    buy_subtotal = sum(i['subtotal'] for i in buy_items)
    pre_courier_total = service_fee + buy_subtotal

    needs_borrow_notice = len(buy_items) > 0 and len(borrow_items) == 0 and not metrics['has_active_loan']
    blocked_by_active_loan = len(borrow_items) > 0 and metrics['has_active_loan']
    can_checkout = (
        user.is_active_member
        and total_count > 0
        and not blocked_by_active_loan
        and (len(borrow_items) > 0 or metrics['has_active_loan'])
    )

    return {
        'authenticated': True,
        'is_active_member': user.is_active_member,
        'book_purchase_enabled': purchase_enabled,
        'total_count': total_count,
        'total_count_bn': to_bn(total_count),
        'borrow_items': borrow_items,
        'buy_items': buy_items,
        'metrics': {
            'combined_count': metrics['combined_count'],
            'combined_count_bn': to_bn(metrics['combined_count']),
            'max_books': metrics['max_books'],
            'max_books_bn': to_bn(metrics['max_books']),
            'combined_mrp': metrics['combined_mrp'],
            'combined_mrp_bn': format_bdt(metrics['combined_mrp']),
            'limit_bdt': metrics['limit_bdt'],
            'limit_bdt_bn': format_bdt(metrics['limit_bdt']),
            'has_active_loan': metrics['has_active_loan'],
        },
        'needs_borrow_notice': needs_borrow_notice,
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
    return JsonResponse({'ok': True, 'cart': serialize_cart(request.user)})


@require_POST
def api_cart_borrow_add(request):
    body = _parse_body(request)
    book_id = body.get('book_id')
    book = get_object_or_404(Book, pk=book_id)

    check = validate_add_borrow(request.user, book)
    if not check.ok:
        status = 401 if check.code == 'LOGIN_REQUIRED' else 400
        return JsonResponse(
            {'ok': False, 'code': check.code, 'message_bn': check.message_bn, 'cart': serialize_cart(request.user)},
            status=status,
        )

    cart = get_or_create_cart(request.user)
    CartBorrowItem.objects.create(cart=cart, book=book)
    return JsonResponse({
        'ok': True,
        'code': 'ADDED',
        'message_bn': 'বইটি আপনার ধারের তালিকায় যোগ হয়েছে।',
        'cart': serialize_cart(request.user),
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
        'cart': serialize_cart(request.user),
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
        status = 401 if check.code == 'LOGIN_REQUIRED' else 400
        return JsonResponse(
            {'ok': False, 'code': check.code, 'message_bn': check.message_bn, 'cart': serialize_cart(request.user)},
            status=status,
        )

    cart = get_or_create_cart(request.user)
    item, created = CartBuyItem.objects.get_or_create(cart=cart, book=book, defaults={'quantity': qty})
    if not created:
        item.quantity = min(5, item.quantity + qty)
        item.save(update_fields=['quantity'])

    return JsonResponse({
        'ok': True,
        'code': 'ADDED',
        'message_bn': 'নতুন কপি কার্টে যোগ হয়েছে (অতিরিক্ত ডেলিভারি চার্জ ৳0)।',
        'cart': serialize_cart(request.user),
    })


@require_POST
def api_cart_buy_update(request):
    if not request.user.is_authenticated:
        return JsonResponse({'ok': False, 'message_bn': 'আগে লগইন করুন।'}, status=401)
    from apps.core.models import is_book_purchase_enabled
    if not is_book_purchase_enabled():
        return JsonResponse(
            {'ok': False, 'message_bn': 'নতুন বই কেনার সার্ভিসটি বর্তমানে সাময়িকভাবে বন্ধ আছে।', 'cart': serialize_cart(request.user)},
            status=400,
        )

    body = _parse_body(request)
    book_id = body.get('book_id')
    try:
        delta = int(body.get('delta', 0))
    except (ValueError, TypeError):
        delta = 0

    cart = get_or_create_cart(request.user)
    item = CartBuyItem.objects.filter(cart=cart, book_id=book_id).first()
    if item:
        new_qty = item.quantity + delta
        if new_qty <= 0:
            item.delete()
        else:
            item.quantity = min(5, new_qty)
            item.save(update_fields=['quantity'])

    return JsonResponse({'ok': True, 'cart': serialize_cart(request.user)})


@require_POST
def api_cart_buy_remove(request):
    if not request.user.is_authenticated:
        return JsonResponse({'ok': False, 'message_bn': 'আগে লগইন করুন।'}, status=401)

    body = _parse_body(request)
    book_id = body.get('book_id')
    cart = get_or_create_cart(request.user)
    CartBuyItem.objects.filter(cart=cart, book_id=book_id).delete()
    return JsonResponse({
        'ok': True,
        'message_bn': 'নতুন কপি কার্ট থেকে সরানো হয়েছে।',
        'cart': serialize_cart(request.user),
    })


def checkout_view(request):
    """Single-page checkout: address selection/inline form, courier zone, COD/MFS, sticky summary."""
    rules = get_effective_rules()

    if not request.user.is_authenticated:
        return render(request, 'circulation/checkout.html', {'gate': 'guest'})

    if not request.user.is_active_member:
        gate = 'pending' if request.user.membership_status == 'pending' else 'inactive'
        return render(request, 'circulation/checkout.html', {'gate': gate})

    cart = get_or_create_cart(request.user)
    borrow_items = list(cart.borrow_items.select_related('book').all())
    purchase_enabled = bool(rules.get('BOOK_PURCHASE_ENABLED', True))
    buy_items = list(cart.buy_items.select_related('book').all()) if purchase_enabled else []

    if not borrow_items and not buy_items:
        return render(request, 'circulation/checkout.html', {'gate': 'empty'})

    active_info = get_active_loan_summary(request.user)
    if not borrow_items and not active_info['has_active_loan']:
        return render(request, 'circulation/checkout.html', {'gate': 'needs_borrow'})

    addresses = list(DeliveryAddress.objects.filter(user=request.user))
    default_addr = next((a for a in addresses if a.is_default), addresses[0] if addresses else None)
    default_zone = (
        LoanOrder.CourierZone.DHAKA_INSIDE
        if (not default_addr or default_addr.district_bn == 'ঢাকা')
        else LoanOrder.CourierZone.DHAKA_OUTSIDE
    )

    checkout_error = ''
    if request.method == 'POST':
        payload = {
            'use_new_address': request.POST.get('use_new_address') == '1' or not addresses,
            'saved_address_id': request.POST.get('saved_address_id'),
            'division_bn': request.POST.get('division_bn'),
            'district_bn': request.POST.get('district_bn'),
            'area_bn': request.POST.get('area_bn'),
            'address_line_bn': request.POST.get('address_line_bn'),
            'phone': request.POST.get('phone'),
            'save_new_address': request.POST.get('save_new_address') in ('on', '1', 'true'),
            'courier_zone': request.POST.get('courier_zone'),
            'payment_method': request.POST.get('payment_method'),
            'mfs_provider': request.POST.get('mfs_provider'),
            'mfs_sender_phone': request.POST.get('mfs_sender_phone'),
            'mfs_trx_id': request.POST.get('mfs_trx_id'),
        }
        try:
            order = place_order(request.user, payload)
            messages.success(request, 'আপনার অর্ডারটি নিশ্চিত হয়েছে!')
            return redirect('circulation:checkout_success', order_code=order.order_code)
        except ValidationError as exc:
            checkout_error = exc.messages[0]

    has_borrow = len(borrow_items) > 0
    service_fee = rules['SERVICE_FEE_BDT'] if has_borrow else 0
    courier_fee = (
        rules['COURIER_DHAKA_OUTSIDE_BDT']
        if default_zone == LoanOrder.CourierZone.DHAKA_OUTSIDE
        else rules['COURIER_DHAKA_INSIDE_BDT']
    ) if has_borrow else 0
    buy_subtotal = sum(i.subtotal for i in buy_items)

    return render(request, 'circulation/checkout.html', {
        'gate': None,
        'borrow_items': borrow_items,
        'buy_items': buy_items,
        'has_borrow': has_borrow,
        'addresses': addresses,
        'default_addr': default_addr,
        'default_zone': default_zone,
        'divisions': BANGLADESH_DIVISIONS,
        'districts': BANGLADESH_DISTRICTS,
        'payment_methods': get_active_payment_methods(),
        'service_fee': service_fee,
        'courier_fee': courier_fee,
        'buy_subtotal': buy_subtotal,
        'initial_total': service_fee + courier_fee + buy_subtotal,
        'checkout_error': checkout_error,
    })


@login_required
def checkout_success_view(request, order_code):
    order = get_object_or_404(
        LoanOrder.objects.prefetch_related('borrowed_books', 'purchased_items'),
        order_code=order_code,
        user=request.user,
    )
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
