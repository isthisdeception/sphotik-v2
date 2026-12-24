"""Authentication views for SPHOTIK (/login/, /signup/, /logout/, /auth/google/)."""

from datetime import timedelta

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from apps.accounts.forms import BanglaLoginForm, BanglaSignupForm
from apps.accounts.models import DeliveryAddress, normalize_bd_phone
from apps.core.constants import BANGLADESH_DISTRICTS, BANGLADESH_DIVISIONS
from apps.core.images import process_avatar_image


def _get_safe_next_url(request, default='/') -> str:
    candidate = request.POST.get('next') or request.GET.get('next') or ''
    if candidate and url_has_allowed_host_and_scheme(
        url=candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return candidate
    return default


def login_view(request):
    next_url = _get_safe_next_url(request, default='/')
    active_tab = 'signup' if request.GET.get('tab') == 'signup' else 'login'

    login_form = BanglaLoginForm(request=request)
    signup_form = BanglaSignupForm()

    if request.method == 'POST' and not request.user.is_authenticated:
        login_form = BanglaLoginForm(request=request, data=request.POST)
        if login_form.is_valid():
            login(request, login_form.get_user())
            messages.success(request, 'সফলভাবে লগইন সম্পন্ন হয়েছে।')
            return redirect(next_url)
        active_tab = 'login'

    return render(request, 'accounts/login.html', {
        'login_form': login_form,
        'signup_form': signup_form,
        'active_tab': active_tab,
        'next_url': next_url,
    })


def signup_view(request):
    next_url = _get_safe_next_url(request, default='/')
    login_form = BanglaLoginForm(request=request)
    signup_form = BanglaSignupForm()

    if request.method == 'POST' and not request.user.is_authenticated:
        signup_form = BanglaSignupForm(data=request.POST, files=request.FILES)
        if signup_form.is_valid():
            user = signup_form.save()
            login(request, user, backend='apps.accounts.backends.EmailOrPhoneBackend')
            messages.success(request, 'আপনার নতুন অ্যাকাউন্ট তৈরি হয়েছে। স্ফটিকে স্বাগতম!')
            return redirect(next_url)

    return render(request, 'accounts/login.html', {
        'login_form': login_form,
        'signup_form': signup_form,
        'active_tab': 'signup',
        'next_url': next_url,
    })


@require_POST
def logout_view(request):
    if request.user.is_authenticated:
        logout(request)
        messages.info(request, 'সফলভাবে লগআউট সম্পন্ন হয়েছে।')
    return redirect('library:home')


def google_auth_placeholder_view(request):
    """django-allauth ready hook for Google OAuth without breaking local development."""
    messages.info(
        request,
        'Google লগইন প্রোডাকশন সেটআপে যুক্ত করা হবে। আপাতত ইমেইল অথবা মোবাইল নম্বর দিয়ে লগইন করুন।',
    )
    next_url = request.GET.get('next', '')
    if next_url:
        return redirect(f'/login/?next={next_url}')
    return redirect('accounts:login')


@login_required
def profile_view(request):
    from apps.circulation.models import LoanOrder, LoanOrderBook, PurchasedBookItem
    from apps.library.models import SavedBook
    from apps.memberships.models import MembershipApplication

    user = request.user
    active_tab = request.GET.get('tab') or 'history'
    if active_tab not in ('history', 'saved', 'account'):
        active_tab = 'history'

    active_loan = (
        LoanOrder.objects.filter(user=user)
        .exclude(status=LoanOrder.Status.COMPLETED)
        .prefetch_related('borrowed_books__book', 'renewal_requests')
        .first()
    )
    return_pickup = None
    has_pending_renewal = False
    if active_loan:
        return_pickup = getattr(active_loan, 'return_pickup', None)
        has_pending_renewal = active_loan.renewal_requests.filter(status='pending').exists()

    past_loan_books = list(
        LoanOrderBook.objects.filter(order__user=user, order__status=LoanOrder.Status.COMPLETED)
        .select_related('order', 'book')
        .order_by('-order__ordered_at', 'id')
    )
    purchased_books = list(
        PurchasedBookItem.objects.filter(user=user)
        .select_related('order', 'book')
        .order_by('-purchased_at', 'id')
    )
    saved_entries = list(
        SavedBook.objects.filter(user=user).select_related('book', 'book__category')
    )
    addresses = list(DeliveryAddress.objects.filter(user=user))
    pending_app = (
        MembershipApplication.objects.filter(user=user, status=MembershipApplication.Status.PENDING).first()
        if not user.is_active_member
        else None
    )

    currently_held_count = active_loan.borrowed_books.count() if active_loan else 0
    lifetime_borrowed_count = len(past_loan_books) + currently_held_count
    total_purchased_count = sum(p.quantity for p in purchased_books)

    loan_steps = [
        (1, 'অর্ডার গৃহীত'),
        (2, 'বই পাঠানো হয়েছে'),
        (3, 'আপনার হাতে'),
        (4, 'ফেরত অনুরোধ'),
        (5, 'ফেরত কুরিয়ার'),
        (6, 'লাইব্রেরিতে ফেরত'),
    ]

    return render(request, 'accounts/profile.html', {
        'active_tab': active_tab,
        'active_loan': active_loan,
        'return_pickup': return_pickup,
        'has_pending_renewal': has_pending_renewal,
        'loan_steps': loan_steps,
        'past_loan_books': past_loan_books,
        'purchased_books': purchased_books,
        'saved_entries': saved_entries,
        'addresses': addresses,
        'pending_app': pending_app,
        'lifetime_borrowed_count': lifetime_borrowed_count,
        'currently_held_count': currently_held_count,
        'total_purchased_count': total_purchased_count,
        'districts': BANGLADESH_DISTRICTS,
        'divisions': BANGLADESH_DIVISIONS,
        'default_pickup_date': (timezone.localdate() + timedelta(days=1)).isoformat(),
        'has_donor_profile': hasattr(user, 'donor_profile'),
    })


@login_required
@require_POST
def profile_avatar_view(request):
    action = request.POST.get('action', 'upload')
    user = request.user

    if action == 'remove':
        if user.profile_image:
            user.profile_image.delete(save=False)
            user.profile_image = None
            user.save(update_fields=['profile_image'])
            messages.info(request, 'প্রোফাইল ছবি সরানো হয়েছে।')
        return redirect('accounts:profile')

    uploaded = request.FILES.get('profile_image')
    if not uploaded:
        messages.warning(request, 'অনুগ্রহ করে একটি ছবি নির্বাচন করুন।')
        return redirect('accounts:profile')

    try:
        processed = process_avatar_image(uploaded)
    except ValidationError as exc:
        messages.warning(request, exc.messages[0])
        return redirect('accounts:profile')

    if user.profile_image:
        user.profile_image.delete(save=False)
    user.profile_image.save(processed.name, processed, save=True)
    messages.success(request, 'আপনার প্রোফাইল ছবি সফলভাবে হালনাগাদ হয়েছে।')
    return redirect('accounts:profile')


@login_required
@require_POST
def profile_update_info_view(request):
    user = request.user
    full_name = (request.POST.get('full_name_bn') or '').strip()
    phone = (request.POST.get('phone') or '').strip()
    district = (request.POST.get('district_bn') or user.district_bn or 'ঢাকা').strip()

    if not full_name:
        messages.warning(request, 'অনুগ্রহ করে আপনার পূর্ণ নাম লিখুন।')
        return redirect('/profile/?tab=account')

    user.full_name_bn = full_name
    if phone:
        norm = normalize_bd_phone(phone) or phone
        from django.contrib.auth import get_user_model
        UserModel = get_user_model()
        if UserModel.objects.filter(phone=norm).exclude(pk=user.pk).exists():
            messages.warning(request, 'এই মোবাইল নম্বরটি অন্য একটি অ্যাকাউন্টে ব্যবহৃত হয়েছে।')
            return redirect('/profile/?tab=account')
        user.phone = norm
    if district in BANGLADESH_DISTRICTS:
        user.district_bn = district
    user.save(update_fields=['full_name_bn', 'phone', 'district_bn'])

    # Keep linked Donor display name / district in sync if present
    if hasattr(user, 'donor_profile') and user.donor_profile:
        donor = user.donor_profile
        donor.display_name_bn = user.full_name_bn
        donor.district_bn = user.district_bn
        donor.save(update_fields=['display_name_bn', 'district_bn'])

    messages.success(request, 'আপনার ব্যক্তিগত তথ্য সংরক্ষিত হয়েছে।')
    return redirect('/profile/?tab=account')


@login_required
@require_POST
def profile_address_add_view(request):
    label = (request.POST.get('label_bn') or 'বাসা').strip()
    division = (request.POST.get('division_bn') or 'ঢাকা').strip()
    district = (request.POST.get('district_bn') or 'ঢাকা').strip()
    area = (request.POST.get('area_bn') or '').strip()
    line = (request.POST.get('address_line_bn') or '').strip()
    phone = (request.POST.get('phone') or request.user.phone or '').strip()

    if not area or not line or not phone:
        messages.warning(request, 'অনুগ্রহ করে ঠিকানার সব আবশ্যক ঘর পূরণ করুন।')
        return redirect('/profile/?tab=account')

    try:
        DeliveryAddress.objects.create(
            user=request.user,
            label_bn=label,
            division_bn=division if division in BANGLADESH_DIVISIONS else 'ঢাকা',
            district_bn=district if district in BANGLADESH_DISTRICTS else 'ঢাকা',
            area_bn=area,
            address_line_bn=line,
            phone=phone,
        )
        messages.success(request, 'নতুন ঠিকানা সংরক্ষণ করা হয়েছে।')
    except ValidationError as exc:
        messages.warning(request, exc.messages[0])
    return redirect('/profile/?tab=account')


@login_required
@require_POST
def profile_address_default_view(request, addr_id):
    addr = get_object_or_404(DeliveryAddress, pk=addr_id, user=request.user)
    addr.is_default = True
    addr.save()
    messages.success(request, 'প্রধান ডেলিভারি ঠিকানা পরিবর্তন হয়েছে।')
    return redirect('/profile/?tab=account')


@login_required
@require_POST
def profile_address_delete_view(request, addr_id):
    addr = get_object_or_404(DeliveryAddress, pk=addr_id, user=request.user)
    was_default = addr.is_default
    addr.delete()
    if was_default:
        first_remaining = DeliveryAddress.objects.filter(user=request.user).first()
        if first_remaining:
            first_remaining.is_default = True
            first_remaining.save()
    messages.info(request, 'ঠিকানাটি মুছে ফেলা হয়েছে।')
    return redirect('/profile/?tab=account')
