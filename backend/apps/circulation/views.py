"""
SPHOTIK (স্ফটিক) — CSRF-Protected Unified Cart JSON API (/api/cart/...)
"""

import json

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from apps.circulation.models import CartBorrowItem, CartBuyItem
from apps.circulation.validators import (
    get_borrow_metrics,
    get_or_create_cart,
    validate_add_borrow,
    validate_add_buy,
)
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
    rules = settings.SPHOTIK_RULES
    if not user or not user.is_authenticated:
        return {
            'authenticated': False,
            'is_active_member': False,
            'total_count': 0,
            'total_count_bn': '০',
            'borrow_items': [],
            'buy_items': [],
            'metrics': None,
            'needs_borrow_notice': False,
            'can_checkout': False,
            'service_fee_bdt': 0,
            'service_fee_bn': '৳০',
            'buy_subtotal_bdt': 0,
            'buy_subtotal_bn': '৳০',
            'pre_courier_total_bdt': 0,
            'pre_courier_total_bn': '৳০',
        }

    cart = get_or_create_cart(user)
    borrow_qs = list(cart.borrow_items.select_related('book', 'book__category').all())
    buy_qs = list(cart.buy_items.select_related('book', 'book__category').all())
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

    needs_borrow_notice = len(buy_items) > 0 and len(borrow_items) == 0
    can_checkout = (
        user.is_active_member
        and total_count > 0
        and (len(borrow_items) > 0 or metrics['has_active_loan'])
    )

    return {
        'authenticated': True,
        'is_active_member': user.is_active_member,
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
        'message_bn': 'নতুন কপি কার্টে যোগ হয়েছে (অতিরিক্ত ডেলিভারি চার্জ ৳০)।',
        'cart': serialize_cart(request.user),
    })


@require_POST
def api_cart_buy_update(request):
    if not request.user.is_authenticated:
        return JsonResponse({'ok': False, 'message_bn': 'আগে লগইন করুন।'}, status=401)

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
