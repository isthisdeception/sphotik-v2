"""
SPHOTIK (স্ফটিক) — Atomic Checkout & Inventory Locking Service
Uses transaction.atomic() + select_for_update() on Book rows to prevent
concurrent double-borrowing of the last available copy.
"""

from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import DeliveryAddress, normalize_bd_phone
from apps.circulation.models import LoanOrder, LoanOrderBook, PurchasedBookItem
from apps.circulation.validators import get_active_loan_summary, get_or_create_cart
from apps.core.constants import BANGLADESH_DISTRICTS, BANGLADESH_DIVISIONS
from apps.core.models import get_active_payment_methods, get_effective_rules, get_payment_method_label
from apps.core.templatetags.sphotik_tags import format_bdt, to_bn
from apps.library.models import Book


@transaction.atomic
def place_order(user, payload: dict) -> LoanOrder:
    """
    Atomically validate cart, lock Book rows (for borrows), decrement available_copies,
    create LoanOrder + LoanOrderBook + PurchasedBookItem, and clear the cart.

    Every order requires a logged-in account:
    - Active Library Member: Borrow-only, Borrow + Buy (round-trip courier + ৳1 library fee, ৳0 extra delivery),
      or Buy-only (one-way delivery fee, ৳0 library fee). Tagged `is_member_order=True`.
    - Normal User (authenticated, not an active member): Buy-only order (one-way delivery fee, ৳0 library fee).
      Tagged `is_member_order=False` so admin clearly distinguishes Normal Users from Active Members.
    """
    if not user or not getattr(user, 'is_authenticated', False):
        raise ValidationError('অর্ডার সম্পন্ন করতে আগে লগইন বা নতুন অ্যাকাউন্ট তৈরি করুন।')

    is_active_member = bool(getattr(user, 'is_active_member', False))
    rules = get_effective_rules()
    purchase_enabled = bool(rules.get('BOOK_PURCHASE_ENABLED', True))

    cart = get_or_create_cart(user)
    borrow_entries = list(cart.borrow_items.select_related('book').all())
    buy_entries = (
        [(entry.book, entry.quantity) for entry in cart.buy_items.select_related('book').all()]
        if purchase_enabled
        else []
    )

    if not borrow_entries and not buy_entries:
        raise ValidationError('আপনার চেকআউট তালিকা খালি। আগে লাইব্রেরি থেকে বই বাছাই করুন।')

    if borrow_entries and not is_active_member:
        raise ValidationError('বই ধার নিতে হলে সক্রিয় সদস্য হতে হবে।')

    active_info = get_active_loan_summary(user) if is_active_member else {
        'has_active_loan': False,
        'held_count': 0,
        'held_mrp': 0,
        'held_book_ids': set(),
    }

    # Strict rule: member cannot borrow more books while previous borrowed books are unreturned
    if borrow_entries and active_info['has_active_loan']:
        raise ValidationError(
            'আপনার কাছে বর্তমানে ধারের বই রয়েছে। আগের বইগুলো লাইব্রেরিতে ফেরত না দেওয়া পর্যন্ত নতুন করে আর বই ধার নেওয়া যাবে না।'
        )

    # 1. Resolve & validate delivery address & recipient details
    use_new_address = bool(payload.get('use_new_address'))
    if not use_new_address and payload.get('saved_address_id'):
        addr = DeliveryAddress.objects.filter(pk=payload['saved_address_id'], user=user).first()
        if not addr:
            raise ValidationError('অনুগ্রহ করে একটি সঠিক ডেলিভারি ঠিকানা নির্বাচন করুন।')
        delivery_name = (payload.get('delivery_name_bn') or user.full_name_bn or str(user)).strip()
        delivery_division = addr.division_bn
        delivery_district = addr.district_bn
        delivery_area = addr.area_bn
        delivery_line = addr.address_line_bn
        delivery_phone = addr.phone
        delivery_whatsapp = normalize_bd_phone(payload.get('whatsapp') or '') or (payload.get('whatsapp') or '').strip() or delivery_phone
        delivery_email = (payload.get('email') or getattr(user, 'email', '') or '').strip()
    else:
        default_name = user.full_name_bn or str(user)
        delivery_name = (payload.get('delivery_name_bn') or default_name).strip()
        delivery_division = (payload.get('division_bn') or 'ঢাকা').strip()
        delivery_district = (payload.get('district_bn') or 'ঢাকা').strip()
        delivery_area = (payload.get('area_bn') or '').strip()
        delivery_line = (payload.get('address_line_bn') or '').strip()
        delivery_phone = normalize_bd_phone(payload.get('phone') or '') or (payload.get('phone') or '').strip()
        raw_wa = (payload.get('whatsapp') or '').strip()
        delivery_whatsapp = normalize_bd_phone(raw_wa) or raw_wa or delivery_phone
        delivery_email = (payload.get('email') or getattr(user, 'email', '') or '').strip()

        if delivery_division not in BANGLADESH_DIVISIONS:
            delivery_division = 'ঢাকা'
        if delivery_district not in BANGLADESH_DISTRICTS:
            delivery_district = 'ঢাকা'
        if not delivery_name:
            raise ValidationError('অনুগ্রহ করে আপনার নাম লিখুন।')
        if not delivery_area or not delivery_line or not delivery_phone:
            raise ValidationError('অনুগ্রহ করে থানা/এলাকা, বিস্তারিত ঠিকানা এবং ফোন নম্বর পূরণ করুন।')

        if payload.get('save_new_address') and DeliveryAddress.objects.filter(user=user).count() < DeliveryAddress.MAX_ADDRESSES_PER_USER:
            DeliveryAddress.objects.create(
                user=user,
                label_bn=f'{delivery_area} ({delivery_district})',
                division_bn=delivery_division,
                district_bn=delivery_district,
                area_bn=delivery_area,
                address_line_bn=delivery_line,
                phone=delivery_phone,
            )

    # 2. Validate courier zone & payment
    courier_zone = payload.get('courier_zone') or LoanOrder.CourierZone.DHAKA_INSIDE
    if courier_zone not in (LoanOrder.CourierZone.DHAKA_INSIDE, LoanOrder.CourierZone.DHAKA_OUTSIDE):
        courier_zone = LoanOrder.CourierZone.DHAKA_INSIDE

    payment_method = payload.get('payment_method') or LoanOrder.PaymentMethod.COD
    if payment_method not in (LoanOrder.PaymentMethod.COD, LoanOrder.PaymentMethod.MFS):
        payment_method = LoanOrder.PaymentMethod.COD

    mfs_provider = ''
    mfs_sender = ''
    mfs_trx = ''
    if payment_method == LoanOrder.PaymentMethod.MFS:
        active_methods = get_active_payment_methods()
        default_provider = active_methods[0]['id'] if active_methods else ''
        provider_id = (payload.get('mfs_provider') or default_provider).strip()
        mfs_provider = get_payment_method_label(provider_id) if provider_id else 'মোবাইল ব্যাংকিং'
        mfs_sender = (payload.get('mfs_sender_phone') or '').strip()
        mfs_trx = (payload.get('mfs_trx_id') or '').strip().upper()
        if not mfs_trx:
            raise ValidationError('অগ্রিম মোবাইল ব্যাংকিংয়ের জন্য Transaction ID লিখুন।')

    # 3. Lock all borrowed & purchased Book rows (ordered by pk to avoid deadlocks) & re-validate stock/caps
    all_book_ids = sorted(
        {entry.book_id for entry in borrow_entries}
        | {book.id for book, _ in buy_entries}
    )
    locked_books = {
        b.id: b
        for b in Book.objects.select_for_update().filter(id__in=all_book_ids).order_by('id')
    } if all_book_ids else {}

    if borrow_entries:
        total_borrow_mrp = 0
        for entry in borrow_entries:
            locked_book = locked_books.get(entry.book_id)
            if not locked_book or locked_book.available_copies <= 0:
                title = locked_book.title_bn if locked_book else 'বইটি'
                raise ValidationError(f'দুঃখিত, “{title}” এই মুহূর্তে শেষ হয়ে গেছে। কার্ট থেকে সরিয়ে আবার চেষ্টা করুন।')
            if locked_book.id in active_info['held_book_ids']:
                raise ValidationError(f'“{locked_book.title_bn}” ইতিমধ্যেই আপনার কাছে ধারে রয়েছে।')
            total_borrow_mrp += locked_book.mrp

        combined_count = active_info['held_count'] + len(borrow_entries)
        if combined_count > user.max_borrow_books:
            raise ValidationError(f'একসাথে সর্বোচ্চ {to_bn(user.max_borrow_books)} টি বই ধার নেওয়া যাবে।')

        combined_mrp = active_info['held_mrp'] + total_borrow_mrp
        if combined_mrp > user.effective_borrow_limit:
            raise ValidationError(
                f'মোট ধারের মূল্য ({format_bdt(combined_mrp)}) আপনার সীমা '
                f'({format_bdt(user.effective_borrow_limit)}) অতিক্রম করেছে।'
            )

    for book, qty in buy_entries:
        locked_book = locked_books.get(book.id, book)
        if not locked_book.can_buy_new:
            raise ValidationError(f'“{locked_book.title_bn}” বইটির নতুন কপি বর্তমানে বিক্রয়ের জন্য উপলব্ধ নয়।')
        if locked_book.new_copy_stock is not None:
            if locked_book.new_copy_stock <= 0:
                raise ValidationError(f'দুঃখিত, “{locked_book.title_bn}” বইটির নতুন কপি বর্তমানে স্টকে নেই।')
            if qty > locked_book.new_copy_stock:
                raise ValidationError(
                    f'“{locked_book.title_bn}” বইটির নতুন কপি স্টকে মাত্র {to_bn(locked_book.new_copy_stock)} টি আছে।'
                )

    # 4. Compute exact fees (live backend-configured courier & service fees)
    has_borrow = len(borrow_entries) > 0
    is_outside = courier_zone == LoanOrder.CourierZone.DHAKA_OUTSIDE

    if has_borrow:
        service_fee = rules['SERVICE_FEE_BDT']
        courier_fee = rules['COURIER_DHAKA_OUTSIDE_BDT'] if is_outside else rules['COURIER_DHAKA_INSIDE_BDT']
    else:
        service_fee = 0
        courier_fee = rules['COURIER_DHAKA_OUTSIDE_SEND_BDT'] if is_outside else rules['COURIER_DHAKA_INSIDE_SEND_BDT']

    buy_subtotal = sum(book.sale_price * qty for book, qty in buy_entries)
    total_payable = service_fee + courier_fee + buy_subtotal

    # 5. Create LoanOrder, snapshots & decrement stock atomically
    # Note: 30-day due_date starts automatically 5 days after dispatch (Reading Active), not at order confirmation
    order = LoanOrder.objects.create(
        user=user,
        is_member_order=is_active_member,
        delivery_name_bn=delivery_name,
        delivery_phone=delivery_phone,
        delivery_whatsapp=delivery_whatsapp,
        delivery_email=delivery_email,
        delivery_division_bn=delivery_division,
        delivery_district_bn=delivery_district,
        delivery_area_bn=delivery_area,
        delivery_address_line_bn=delivery_line,
        courier_zone=courier_zone,
        payment_method=payment_method,
        mfs_provider=mfs_provider,
        mfs_sender_phone=mfs_sender,
        mfs_trx_id=mfs_trx,
        service_fee_bdt=service_fee,
        courier_fee_bdt=courier_fee,
        buy_subtotal_bdt=buy_subtotal,
        total_payable_bdt=total_payable,
        status=LoanOrder.Status.RECEIVED,
        due_date=None,
    )

    for entry in borrow_entries:
        locked_book = locked_books[entry.book_id]
        locked_book.available_copies -= 1
        locked_book.save(update_fields=['available_copies'])
        LoanOrderBook.objects.create(
            order=order,
            book=locked_book,
            title_bn_snapshot=locked_book.title_bn,
            author_bn_snapshot=locked_book.author_bn,
            mrp_snapshot=locked_book.mrp,
        )

    for book, qty in buy_entries:
        locked_book = locked_books.get(book.id, book)
        if locked_book.new_copy_stock is not None:
            locked_book.new_copy_stock = max(0, locked_book.new_copy_stock - qty)
            locked_book.save(update_fields=['new_copy_stock'])
        PurchasedBookItem.objects.create(
            order=order,
            user=user,
            book=locked_book,
            title_bn_snapshot=locked_book.title_bn,
            author_bn_snapshot=locked_book.author_bn,
            unit_sale_price_bdt=locked_book.sale_price,
            quantity=qty,
            subtotal_bdt=locked_book.sale_price * qty,
            delivery_fee_bdt=0,
        )

    # Clear DB cart
    cart.borrow_items.all().delete()
    cart.buy_items.all().delete()

    return order


AUTO_READING_DELAY_DAYS = 5


def sync_auto_reading_orders(user=None) -> int:
    """
    Automatically transition DISPATCHED orders exactly 5 days after `dispatched_at`:
    - Loan orders (with borrowed_books) -> Step 3 (DELIVERED / Reading Active) with 30-day due_date.
    - Purchase-only orders (no borrowed_books) -> Step 3 (COMPLETED / Delivered).
    """
    delay_days = settings.SPHOTIK_RULES.get('AUTO_READING_DELAY_DAYS', AUTO_READING_DELAY_DAYS)
    loan_days = settings.SPHOTIK_RULES.get('LOAN_DAYS', 30)
    cutoff = timezone.now() - timedelta(days=delay_days)

    # 1. Loan orders -> Reading Active (30-day window starts on day 5)
    loan_qs = LoanOrder.objects.filter(
        status=LoanOrder.Status.DISPATCHED,
        dispatched_at__isnull=False,
        dispatched_at__lte=cutoff,
        borrowed_books__isnull=False,
    ).distinct()
    if user is not None and getattr(user, 'pk', None):
        loan_qs = loan_qs.filter(user=user)

    updated = 0
    for order_id in loan_qs.values_list('pk', flat=True):
        with transaction.atomic():
            locked = LoanOrder.objects.select_for_update().get(pk=order_id)
            if (
                locked.status != LoanOrder.Status.DISPATCHED
                or not locked.dispatched_at
                or locked.dispatched_at > cutoff
            ):
                continue
            reading_start_dt = locked.dispatched_at + timedelta(days=delay_days)
            reading_start_date = timezone.localtime(reading_start_dt).date()
            locked.status = LoanOrder.Status.DELIVERED
            locked.delivered_at = reading_start_dt
            locked.due_date = reading_start_date + timedelta(days=loan_days)
            locked.save(update_fields=['status', 'delivered_at', 'due_date'])
            updated += 1

    # 2. Purchase-only orders -> Auto-mark Delivered (COMPLETED) 5 days after dispatch
    purchase_qs = LoanOrder.objects.filter(
        status=LoanOrder.Status.DISPATCHED,
        dispatched_at__isnull=False,
        dispatched_at__lte=cutoff,
        borrowed_books__isnull=True,
        purchased_items__isnull=False,
    ).distinct()
    if user is not None and getattr(user, 'pk', None):
        purchase_qs = purchase_qs.filter(user=user)

    for order_id in purchase_qs.values_list('pk', flat=True):
        with transaction.atomic():
            locked = LoanOrder.objects.select_for_update().get(pk=order_id)
            if (
                locked.status != LoanOrder.Status.DISPATCHED
                or not locked.dispatched_at
                or locked.dispatched_at > cutoff
            ):
                continue
            delivered_dt = locked.dispatched_at + timedelta(days=delay_days)
            locked.status = LoanOrder.Status.COMPLETED
            locked.delivered_at = delivered_dt
            locked.completed_at = delivered_dt
            locked.save(update_fields=['status', 'delivered_at', 'completed_at'])
            updated += 1

    return updated


@transaction.atomic
def mark_order_dispatched(order: LoanOrder, tracking_info: str = '') -> LoanOrder:
    """
    Transition a confirmed loan order to Dispatched (Step 2 of 5).
    5 days after dispatched_at, sync_auto_reading_orders() automatically activates
    Step 3 (Reading Active) and begins the 30-day reading window.
    """
    locked = LoanOrder.objects.select_for_update().get(pk=order.pk)
    if locked.status == LoanOrder.Status.COMPLETED:
        return locked
    locked.status = LoanOrder.Status.DISPATCHED
    if not locked.dispatched_at:
        locked.dispatched_at = timezone.now()
    if tracking_info:
        locked.courier_tracking_info = tracking_info.strip()
    elif locked.courier_tracking_info == 'কুরিয়ার বুকিং প্রক্রিয়াধীন':
        locked.courier_tracking_info = ''
    locked.save(update_fields=['status', 'dispatched_at', 'courier_tracking_info'])
    return locked


@transaction.atomic
def mark_order_delivered(order: LoanOrder) -> LoanOrder:
    """Activate Reading (Step 3 of 5) immediately and start the 30-day reading countdown."""
    locked = LoanOrder.objects.select_for_update().get(pk=order.pk)
    if locked.status == LoanOrder.Status.COMPLETED:
        return locked
    now = timezone.now()
    loan_days = settings.SPHOTIK_RULES.get('LOAN_DAYS', 30)
    locked.status = LoanOrder.Status.DELIVERED
    if not locked.dispatched_at:
        locked.dispatched_at = now
    locked.delivered_at = now
    locked.due_date = timezone.localdate() + timedelta(days=loan_days)
    locked.save(update_fields=['status', 'dispatched_at', 'delivered_at', 'due_date'])
    return locked


@transaction.atomic
def extend_order_due_date(order: LoanOrder, extra_days: int) -> LoanOrder:
    """Directly extend a loan order's due_date by extra_days (e.g. after admin calls member)."""
    locked = LoanOrder.objects.select_for_update().get(pk=order.pk)
    if locked.status == LoanOrder.Status.COMPLETED or extra_days <= 0:
        return locked
    base_date = locked.due_date or timezone.localdate()
    locked.due_date = base_date + timedelta(days=int(extra_days))
    locked.save(update_fields=['due_date'])
    return locked


@transaction.atomic
def assign_return_courier(
    order: LoanOrder,
    return_courier_id: str = '',
    return_courier_info: str = '',
) -> LoanOrder:
    """Assign return pickup courier & parcel ID after member requests return (Step 4 of 5)."""
    locked = LoanOrder.objects.select_for_update().get(pk=order.pk)
    if locked.status == LoanOrder.Status.COMPLETED:
        return locked
    now = timezone.now()
    locked.status = LoanOrder.Status.RETURN_COURIER_ASSIGNED
    if not locked.return_requested_at:
        locked.return_requested_at = now
    locked.return_courier_assigned_at = now
    if return_courier_id:
        locked.return_courier_id = return_courier_id.strip()
    if return_courier_info:
        locked.return_courier_info = return_courier_info.strip()
    elif locked.return_courier_id and not locked.return_courier_info:
        locked.return_courier_info = f'ফেরত কুরিয়ার আইডি: {locked.return_courier_id}'
    elif not locked.return_courier_info:
        locked.return_courier_info = f'ফেরত কুরিয়ার নির্ধারিত হয়েছে · {locked.order_code}'
    locked.save(update_fields=[
        'status',
        'return_requested_at',
        'return_courier_assigned_at',
        'return_courier_id',
        'return_courier_info',
    ])

    from apps.circulation.models import ReturnPickupRequest
    ReturnPickupRequest.objects.filter(order=locked).update(
        status=ReturnPickupRequest.Status.SCHEDULED
    )
    return locked


@transaction.atomic
def restore_stock_for_unreturned_order(order: LoanOrder) -> None:
    """Restore borrowed library copies if an unreturned order is deleted/cancelled."""
    locked = LoanOrder.objects.select_for_update().get(pk=order.pk)
    if locked.status == LoanOrder.Status.COMPLETED:
        return
    book_ids = sorted(
        entry.book_id
        for entry in locked.borrowed_books.all()
        if entry.book_id
    )
    if not book_ids:
        return
    books_map = {
        b.id: b
        for b in Book.objects.select_for_update().filter(id__in=book_ids).order_by('id')
    }
    for book_id in book_ids:
        book = books_map.get(book_id)
        if book:
            book.available_copies = min(book.total_copies, book.available_copies + 1)
            book.save(update_fields=['available_copies'])


@transaction.atomic
def deduct_stock_for_reopened_order(order: LoanOrder) -> None:
    """Re-deduct borrowed library copies if a COMPLETED order is moved back to an active stage."""
    locked = LoanOrder.objects.select_for_update().get(pk=order.pk)
    book_ids = sorted(
        entry.book_id
        for entry in locked.borrowed_books.all()
        if entry.book_id
    )
    if not book_ids:
        return
    books_map = {
        b.id: b
        for b in Book.objects.select_for_update().filter(id__in=book_ids).order_by('id')
    }
    for book_id in book_ids:
        book = books_map.get(book_id)
        if book:
            book.available_copies = max(0, book.available_copies - 1)
            book.save(update_fields=['available_copies'])


@transaction.atomic
def complete_order_and_restore_stock(order: LoanOrder) -> LoanOrder:
    """
    Idempotently mark a returned order Completed (Stage 6: Returned to Library) and
    atomically restore available_copies (capped at total_copies) for every borrowed book.
    """
    locked = LoanOrder.objects.select_for_update().get(pk=order.pk)
    if locked.status == LoanOrder.Status.COMPLETED:
        return locked

    book_ids = sorted(
        entry.book_id
        for entry in locked.borrowed_books.all()
        if entry.book_id
    )
    if book_ids:
        books_map = {
            b.id: b
            for b in Book.objects.select_for_update().filter(id__in=book_ids).order_by('id')
        }
        for book_id in book_ids:
            book = books_map.get(book_id)
            if book:
                book.available_copies = min(book.total_copies, book.available_copies + 1)
                book.save(update_fields=['available_copies'])

    locked.status = LoanOrder.Status.COMPLETED
    locked.completed_at = timezone.now()
    locked.save(update_fields=['status', 'completed_at'])

    from apps.circulation.models import ReturnPickupRequest
    ReturnPickupRequest.objects.filter(order=locked).update(
        status=ReturnPickupRequest.Status.PICKED_UP
    )
    return locked


@transaction.atomic
def approve_renewal_request(renewal) -> object:
    """Approve a pending LoanRenewalRequest and extend the order's due_date."""
    from apps.circulation.models import LoanRenewalRequest

    locked_req = LoanRenewalRequest.objects.select_for_update().select_related('order').get(pk=renewal.pk)
    if locked_req.status == LoanRenewalRequest.Status.APPROVED:
        return locked_req

    order = LoanOrder.objects.select_for_update().get(pk=locked_req.order_id)
    base_date = order.due_date or timezone.localdate()
    order.due_date = base_date + timedelta(days=locked_req.requested_extra_days)
    order.save(update_fields=['due_date'])

    locked_req.status = LoanRenewalRequest.Status.APPROVED
    locked_req.save(update_fields=['status'])
    return locked_req


@transaction.atomic
def approve_pending_renewals_for_order(order: LoanOrder) -> int:
    """Approve all pending renewal requests belonging to an order."""
    from apps.circulation.models import LoanRenewalRequest

    pending = list(
        LoanRenewalRequest.objects.filter(order=order, status=LoanRenewalRequest.Status.PENDING)
    )
    for req in pending:
        approve_renewal_request(req)
    return len(pending)
