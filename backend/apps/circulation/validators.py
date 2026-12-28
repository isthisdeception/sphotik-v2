"""
SPHOTIK (স্ফটিক) — Strict Server-Side Cart & Borrowing Cap Validators
Enforces every locked Sphotik business rule server-side:
- Active & non-expired membership
- Max 5 books simultaneously (currently held + borrow cart)
- Max min(user.borrow_limit_bdt, ৳3,000) total MRP (currently held + borrow cart)
- Book available_copies > 0
- Discounted new copy requires active membership, can_buy_new=True, and either
  >=1 borrow book in cart OR an active loan.
"""

from dataclasses import dataclass

from django.conf import settings

from apps.accounts.models import User
from apps.circulation.models import Cart, CartBorrowItem
from apps.core.templatetags.sphotik_tags import format_bdt, to_bn
from apps.library.models import Book


@dataclass
class ValidationResult:
    ok: bool
    code: str
    message_bn: str = ''


def get_or_create_cart(user) -> Cart:
    cart, _ = Cart.objects.get_or_create(user=user)
    return cart


def get_active_loan_summary(user) -> dict:
    """
    Returns currently held books summary from non-completed LoanOrders.
    Gracefully returns zeros before Step 8 introduces LoanOrder.
    """
    try:
        from apps.circulation.models import LoanOrder, LoanOrderBook

        active_orders = LoanOrder.objects.filter(user=user).exclude(
            status=LoanOrder.Status.COMPLETED
        )
        if not active_orders.exists():
            return {'has_active_loan': False, 'held_count': 0, 'held_mrp': 0, 'held_book_ids': set()}

        held_books = list(LoanOrderBook.objects.filter(order__in=active_orders))
        return {
            'has_active_loan': len(held_books) > 0,
            'held_count': len(held_books),
            'held_mrp': sum(b.mrp_snapshot for b in held_books),
            'held_book_ids': {b.book_id for b in held_books if b.book_id},
        }
    except Exception:
        return {'has_active_loan': False, 'held_count': 0, 'held_mrp': 0, 'held_book_ids': set()}


def get_borrow_metrics(user, cart: Cart) -> dict:
    rules = settings.SPHOTIK_RULES
    active_info = get_active_loan_summary(user)
    cart_items = list(cart.borrow_items.select_related('book').all())

    cart_count = len(cart_items)
    cart_mrp = sum(item.book.mrp for item in cart_items)
    combined_count = active_info['held_count'] + cart_count
    combined_mrp = active_info['held_mrp'] + cart_mrp

    max_books = user.max_borrow_books if user.is_active_member else rules['MAX_BORROW_BOOKS']
    limit_bdt = user.effective_borrow_limit if user.is_active_member else 0

    return {
        'has_active_loan': active_info['has_active_loan'],
        'held_count': active_info['held_count'],
        'held_mrp': active_info['held_mrp'],
        'held_book_ids': active_info['held_book_ids'],
        'cart_count': cart_count,
        'cart_mrp': cart_mrp,
        'combined_count': combined_count,
        'combined_mrp': combined_mrp,
        'max_books': max_books,
        'limit_bdt': limit_bdt,
        'remaining_books': max(0, max_books - combined_count),
        'remaining_bdt': max(0, limit_bdt - combined_mrp),
    }


def validate_add_borrow(user, book: Book) -> ValidationResult:
    if not user or not user.is_authenticated:
        return ValidationResult(
            ok=False,
            code='LOGIN_REQUIRED',
            message_bn='বই ধার নিতে হলে আগে লগইন করে স্ফটিক-এর সদস্য হতে হবে।',
        )

    if user.membership_status == User.MembershipStatus.PENDING:
        return ValidationResult(
            ok=False,
            code='MEMBERSHIP_PENDING',
            message_bn='আপনার সদস্যপদের আবেদনটি অ্যাডমিন যাচাইকরণ অপেক্ষমাণ রয়েছে। সক্রিয় হলেই বই ধার নিতে পারবেন।',
        )

    if user.is_membership_expired:
        return ValidationResult(
            ok=False,
            code='MEMBERSHIP_EXPIRED',
            message_bn='আপনার 3 বছর মেয়াদি সদস্যপদের মেয়াদ শেষ হয়েছে। অনুগ্রহ করে সদস্যপদ নবায়ন করুন।',
        )

    if not user.is_active_member:
        return ValidationResult(
            ok=False,
            code='MEMBERSHIP_REQUIRED',
            message_bn='বই ধার নিতে হলে আগে স্ফটিক-এর সদস্য হতে হবে।',
        )

    if book.available_copies <= 0:
        return ValidationResult(
            ok=False,
            code='UNAVAILABLE',
            message_bn='এই বইটির কোনো কপি বর্তমানে লাইব্রেরিতে নেই — এখন ধারে আছে।',
        )

    cart = get_or_create_cart(user)
    if CartBorrowItem.objects.filter(cart=cart, book=book).exists():
        return ValidationResult(
            ok=False,
            code='ALREADY_IN_CART',
            message_bn='এই বইটি ইতিমধ্যেই আপনার ধারের তালিকায় যুক্ত আছে।',
        )

    metrics = get_borrow_metrics(user, cart)
    if metrics['has_active_loan']:
        return ValidationResult(
            ok=False,
            code='RETURN_EXISTING_LOAN_FIRST',
            message_bn='আপনার কাছে বর্তমানে ধারের বই রয়েছে। আগের বইগুলো লাইব্রেরিতে ফেরত না দেওয়া পর্যন্ত নতুন করে আর বই ধার নেওয়া যাবে না।',
        )

    if book.id in metrics['held_book_ids']:
        return ValidationResult(
            ok=False,
            code='ALREADY_HELD',
            message_bn='এই বইটি বর্তমানে আপনার কাছেই ধারে রয়েছে।',
        )

    if metrics['combined_count'] + 1 > metrics['max_books']:
        return ValidationResult(
            ok=False,
            code='MAX_BOOKS_REACHED',
            message_bn=f'একসাথে সর্বোচ্চ {to_bn(metrics["max_books"])}টি বই ধার নেওয়া যাবে।',
        )

    if metrics['combined_mrp'] + book.mrp > metrics['limit_bdt']:
        return ValidationResult(
            ok=False,
            code='LIMIT_EXCEEDED',
            message_bn=(
                f'এই বইটি ({format_bdt(book.mrp)}) যোগ করলে আপনার ধারের সীমা '
                f'({format_bdt(metrics["limit_bdt"])}) অতিক্রম করবে। '
                f'অবশিষ্ট সীমা: {format_bdt(metrics["remaining_bdt"])}।'
            ),
        )

    return ValidationResult(ok=True, code='OK')


def validate_add_buy(user, book: Book) -> ValidationResult:
    from apps.core.models import is_book_purchase_enabled

    if not is_book_purchase_enabled():
        return ValidationResult(
            ok=False,
            code='PURCHASE_DISABLED',
            message_bn='নতুন বই কেনার সার্ভিসটি বর্তমানে সাময়িকভাবে বন্ধ আছে।',
        )

    if not book.can_buy_new:
        return ValidationResult(
            ok=False,
            code='NOT_FOR_SALE',
            message_bn='এই বইটির নতুন কপি বর্তমানে বিক্রয়ের জন্য উপলব্ধ নয়।',
        )

    if not user or not user.is_authenticated:
        return ValidationResult(
            ok=False,
            code='LOGIN_REQUIRED',
            message_bn='ডিসকাউন্টে নতুন বই কেনার সুবিধা কেবল সক্রিয় সদস্যদের জন্য। আগে লগইন করে সদস্য হোন।',
        )

    if user.membership_status == User.MembershipStatus.PENDING:
        return ValidationResult(
            ok=False,
            code='MEMBERSHIP_PENDING',
            message_bn='আপনার সদস্যপদ সক্রিয় হলেই ধারের বইয়ের সাথে ডিসকাউন্টে নতুন কপি কিনতে পারবেন।',
        )

    if not user.is_active_member:
        return ValidationResult(
            ok=False,
            code='MEMBERSHIP_REQUIRED',
            message_bn='ডিসকাউন্টে নতুন বই কেনার সুবিধা কেবল সক্রিয় সদস্যদের জন্য।',
        )

    cart = get_or_create_cart(user)
    has_borrow_in_cart = cart.borrow_items.exists()
    active_info = get_active_loan_summary(user)

    if not has_borrow_in_cart and not active_info['has_active_loan']:
        return ValidationResult(
            ok=False,
            code='NEEDS_BORROW_ORDER',
            message_bn='নতুন বই ডিসকাউন্টে ও বিনামূল্যে ডেলিভারিতে পেতে অন্তত 1টি ধারের বই কার্টে যোগ করুন।',
        )

    return ValidationResult(ok=True, code='OK')
