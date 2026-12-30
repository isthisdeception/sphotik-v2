"""Authentication views for SPHOTIK (/login/, /signup/, /logout/, /auth/google/, /verify-email/)."""

import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from apps.accounts.email_verification import send_verification_email, verify_email_token
from apps.accounts.forms import BanglaLoginForm, BanglaSignupForm
from apps.accounts.password_reset import send_password_reset_email, validate_password_reset_token
from apps.accounts.google_oauth import (
    GoogleOAuthError,
    build_google_auth_url,
    exchange_code_for_userinfo,
    get_google_redirect_uri,
    get_or_create_google_user,
    is_google_oauth_configured,
)
from apps.accounts.models import DeliveryAddress, User, normalize_bd_phone
from apps.core.constants import BANGLADESH_DISTRICTS, BANGLADESH_DIVISIONS
from apps.core.images import MAX_AVATAR_UPLOAD_MB, process_avatar_image


def _get_safe_next_url(request, default='/') -> str:
    candidate = request.POST.get('next') or request.GET.get('next') or ''
    if candidate and url_has_allowed_host_and_scheme(
        url=candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return candidate
    return default


def _claim_session_membership_applications(request, user):
    """Attach any guest membership/donation application submitted in this browser session to user."""
    if not user or not getattr(user, 'pk', None):
        return
    from apps.memberships.models import MembershipApplication

    codes = []
    for key in ('last_membership_app_code', 'last_donate_app_code'):
        code = (request.session.get(key) or '').strip()
        if code:
            codes.append((key, code))

    if not codes:
        return

    for key, code in codes:
        app = MembershipApplication.objects.filter(
            application_code=code,
            user__isnull=True,
        ).first()
        if app is not None:
            app.user = user
            app.save(update_fields=['user'])
            if user.membership_status == User.MembershipStatus.NONE:
                user.membership_status = User.MembershipStatus.PENDING
                user.membership_path = app.path
                update_fields = ['membership_status', 'membership_path']
                if not user.full_name_bn and app.full_name_bn:
                    user.full_name_bn = app.full_name_bn
                    update_fields.append('full_name_bn')
                if not user.phone and app.phone and not User.objects.filter(phone=app.phone).exclude(pk=user.pk).exists():
                    user.phone = app.phone
                    update_fields.append('phone')
                user.save(update_fields=update_fields)
        request.session.pop(key, None)


def login_view(request):
    next_url = _get_safe_next_url(request, default='/')
    if request.GET.get('tab') == 'signup':
        return redirect(f'/signup/?next={next_url}' if next_url != '/' else 'accounts:signup')

    login_form = BanglaLoginForm(request=request)
    unverified_email = ''

    if request.method == 'POST' and not request.user.is_authenticated:
        login_form = BanglaLoginForm(request=request, data=request.POST)
        if login_form.is_valid():
            logged_in_user = login_form.get_user()
            login(request, logged_in_user)
            _claim_session_membership_applications(request, logged_in_user)
            messages.success(request, 'সফলভাবে লগইন সম্পন্ন হয়েছে।')
            return redirect(next_url)
        if login_form.unverified_user:
            unverified_email = login_form.unverified_user.email or ''
            request.session['pending_verification_email'] = unverified_email
            request.session['pending_verification_next'] = next_url

    return render(request, 'accounts/login.html', {
        'login_form': login_form,
        'next_url': next_url,
        'unverified_email': unverified_email,
        'google_oauth_enabled': is_google_oauth_configured(),
    })


def signup_view(request):
    next_url = _get_safe_next_url(request, default='/')
    signup_form = BanglaSignupForm()

    if request.method == 'POST' and not request.user.is_authenticated:
        signup_form = BanglaSignupForm(data=request.POST)
        if signup_form.is_valid():
            user = signup_form.save()
            _claim_session_membership_applications(request, user)
            verify_url = send_verification_email(request, user)
            request.session['pending_verification_email'] = user.email
            request.session['pending_verification_next'] = next_url
            if settings.DEBUG and 'console' in settings.EMAIL_BACKEND.lower():
                request.session['debug_verification_url'] = verify_url
            messages.success(
                request,
                'অ্যাকাউন্ট তৈরি হয়েছে! লগইন করতে আপনার ইমেইলে পাঠানো ভেরিফিকেশন লিংকে ক্লিক করুন।',
            )
            return redirect('accounts:verify_email_sent')

    return render(request, 'accounts/signup.html', {
        'signup_form': signup_form,
        'next_url': next_url,
        'google_oauth_enabled': is_google_oauth_configured(),
    })


def verify_email_sent_view(request):
    email = request.session.get('pending_verification_email', '')
    debug_url = request.session.get('debug_verification_url', '') if settings.DEBUG else ''
    return render(request, 'accounts/verify_email_sent.html', {
        'pending_email': email,
        'debug_verification_url': debug_url,
    })


@require_POST
def resend_verification_email_view(request):
    email = (request.POST.get('email') or request.session.get('pending_verification_email') or '').strip().lower()
    if not email:
        messages.warning(request, 'অনুগ্রহ করে আপনার ইমেইল ঠিকানা লিখুন।')
        return redirect('accounts:verify_email_sent')

    user = User.objects.filter(email__iexact=email).first()
    if user and not user.email_verified:
        verify_url = send_verification_email(request, user)
        request.session['pending_verification_email'] = user.email
        if settings.DEBUG and 'console' in settings.EMAIL_BACKEND.lower():
            request.session['debug_verification_url'] = verify_url
        messages.success(request, 'নতুন ভেরিফিকেশন লিংক আপনার ইমেইলে পাঠানো হয়েছে।')
    elif user and user.email_verified:
        messages.info(request, 'এই ইমেইলটি ইতিমধ্যেই ভেরিফাই করা আছে। এখন লগইন করুন।')
        return redirect('accounts:login')
    else:
        # Avoid leaking whether email exists
        messages.info(request, 'এই ইমেইলে কোনো আনভেরিফাইড অ্যাকাউন্ট থাকলে নতুন লিংক পাঠানো হয়েছে।')

    return redirect('accounts:verify_email_sent')


def verify_email_confirm_view(request, token):
    user, error_bn = verify_email_token(token)
    if error_bn or user is None:
        messages.warning(request, error_bn or 'ভেরিফিকেশন লিংকটি কার্যকর নয়।')
        return redirect('accounts:verify_email_sent')

    next_url = request.session.pop('pending_verification_next', '/') or '/'
    request.session.pop('pending_verification_email', None)
    request.session.pop('debug_verification_url', None)

    login(request, user, backend='apps.accounts.backends.EmailOrPhoneBackend')
    _claim_session_membership_applications(request, user)
    messages.success(request, 'আপনার ইমেইল সফলভাবে ভেরিফাই হয়েছে! স্ফটিকে স্বাগতম।')
    if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        next_url = '/'
    return redirect(next_url)


@require_POST
def logout_view(request):
    if request.user.is_authenticated:
        logout(request)
        messages.info(request, 'সফলভাবে লগআউট সম্পন্ন হয়েছে।')
    return redirect('library:home')


def google_auth_start_view(request):
    """Redirect user to Google OAuth 2.0 consent screen."""
    next_url = _get_safe_next_url(request, default='/')
    if not is_google_oauth_configured():
        callback_uri = get_google_redirect_uri(request)
        messages.info(
            request,
            f'Google লগইন চালু করতে .env ফাইলে GOOGLE_CLIENT_ID এবং GOOGLE_CLIENT_SECRET যুক্ত করুন (Callback URL: {callback_uri})।',
        )
        return redirect(f'/login/?next={next_url}' if next_url != '/' else 'accounts:login')

    state = secrets.token_urlsafe(32)
    request.session['google_oauth_state'] = state
    request.session['google_oauth_next'] = next_url
    return redirect(build_google_auth_url(request, state))


def google_auth_callback_view(request):
    """Handle Google OAuth 2.0 callback, verify state, exchange code, and log in user."""
    expected_state = request.session.pop('google_oauth_state', None)
    next_url = request.session.pop('google_oauth_next', '/') or '/'

    if request.GET.get('error'):
        messages.warning(request, 'Google লগইন বাতিল করা হয়েছে।')
        return redirect('accounts:login')

    received_state = request.GET.get('state', '')
    code = request.GET.get('code', '')
    if not expected_state or not received_state or not secrets.compare_digest(expected_state, received_state):
        messages.warning(request, 'নিরাপত্তা যাচাই (OAuth state) ব্যর্থ হয়েছে। অনুগ্রহ করে আবার চেষ্টা করুন।')
        return redirect('accounts:login')

    if not code:
        messages.warning(request, 'Google থেকে অনুমোদন কোড পাওয়া যায়নি।')
        return redirect('accounts:login')

    try:
        redirect_uri = get_google_redirect_uri(request)
        userinfo = exchange_code_for_userinfo(code, redirect_uri)
        user = get_or_create_google_user(userinfo)
    except GoogleOAuthError as exc:
        messages.warning(request, str(exc))
        return redirect('accounts:login')

    login(request, user, backend='apps.accounts.backends.EmailOrPhoneBackend')
    _claim_session_membership_applications(request, user)
    messages.success(request, 'Google অ্যাকাউন্ট দিয়ে সফলভাবে লগইন সম্পন্ন হয়েছে।')
    if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        next_url = '/'
    return redirect(next_url)


def password_reset_request_view(request):
    """Forgot Password page (/forgot-password/) — emails a single-use reset link."""
    form_error = ''
    submitted_email = ''

    if request.method == 'POST':
        submitted_email = (request.POST.get('email') or '').strip().lower()
        if not submitted_email or '@' not in submitted_email:
            form_error = 'অনুগ্রহ করে একটি সঠিক ইমেইল ঠিকানা লিখুন।'
        else:
            request.session['password_reset_email'] = submitted_email
            request.session.pop('debug_password_reset_url', None)

            user = User.objects.filter(email__iexact=submitted_email, is_active=True).first()
            if user:
                reset_url = send_password_reset_email(request, user)
                if settings.DEBUG and 'console' in settings.EMAIL_BACKEND.lower():
                    request.session['debug_password_reset_url'] = reset_url
            messages.success(request, 'আপনার ইমেইলে পাসওয়ার্ড রিসেট লিংক পাঠানো হয়েছে।')
            return redirect('accounts:password_reset_done')

    return render(request, 'accounts/password_reset_request.html', {
        'form_error': form_error,
        'submitted_email': submitted_email,
    })


def password_reset_done_view(request):
    """Confirmation screen after requesting a password reset email."""
    return render(request, 'accounts/password_reset_done.html', {
        'reset_email': request.session.get('password_reset_email', ''),
        'debug_reset_url': request.session.get('debug_password_reset_url', '') if settings.DEBUG else '',
    })


def password_reset_confirm_view(request, uidb64, token):
    """Set a new password from a single-use reset link (/reset-password/<uidb64>/<token>/)."""
    user = validate_password_reset_token(uidb64, token)
    if user is None:
        return render(request, 'accounts/password_reset_confirm.html', {'invalid_link': True})

    form_error = ''
    if request.method == 'POST':
        p1 = request.POST.get('new_password1') or ''
        p2 = request.POST.get('new_password2') or ''
        if len(p1) < 6:
            form_error = 'নতুন পাসওয়ার্ড কমপক্ষে 6 অক্ষরের হতে হবে।'
        elif p1 != p2:
            form_error = 'দুটি পাসওয়ার্ড মেলেনি। অনুগ্রহ করে একই পাসওয়ার্ড লিখুন।'
        else:
            user.set_password(p1)
            if not user.email_verified:
                user.email_verified = True
                user.email_verified_at = timezone.now()
            if user.auth_provider == User.AuthProvider.GOOGLE:
                user.auth_provider = User.AuthProvider.BOTH
            user.save(update_fields=['password', 'email_verified', 'email_verified_at', 'auth_provider'])
            request.session.pop('password_reset_email', None)
            request.session.pop('debug_password_reset_url', None)
            messages.success(request, 'আপনার পাসওয়ার্ড সফলভাবে পরিবর্তন হয়েছে। এখন নতুন পাসওয়ার্ড দিয়ে লগইন করুন।')
            return redirect('accounts:login')

    return render(request, 'accounts/password_reset_confirm.html', {
        'invalid_link': False,
        'form_error': form_error,
    })


@login_required
def profile_view(request):
    from apps.circulation.models import LoanOrder, LoanOrderBook, PurchasedBookItem
    from apps.circulation.services import sync_auto_reading_orders
    from apps.library.models import SavedBook
    from apps.memberships.models import MembershipApplication

    user = request.user
    sync_auto_reading_orders(user=user)
    active_tab = request.GET.get('tab') or 'history'
    if active_tab not in ('history', 'saved', 'account'):
        active_tab = 'history'

    active_loan = (
        LoanOrder.objects.filter(user=user, borrowed_books__isnull=False)
        .exclude(status=LoanOrder.Status.COMPLETED)
        .distinct()
        .prefetch_related('borrowed_books__book', 'purchased_items__book', 'renewal_requests')
        .first()
    )
    active_loan_purchased_items = list(active_loan.purchased_items.all()) if active_loan else []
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
        (5, 'লাইব্রেরিতে ফেরত'),
    ]

    active_loan_step = 0
    if active_loan:
        if active_loan.step_index <= 4:
            active_loan_step = active_loan.step_index
        elif active_loan.step_index == 5:
            active_loan_step = 4
        else:
            active_loan_step = 5

    active_purchase_orders = list(
        LoanOrder.objects.filter(
            user=user,
            borrowed_books__isnull=True,
            purchased_items__isnull=False,
        )
        .exclude(status__in=(LoanOrder.Status.DELIVERED, LoanOrder.Status.COMPLETED))
        .distinct()
        .prefetch_related('purchased_items__book')
        .order_by('-ordered_at')
    )
    for po in active_purchase_orders:
        po.purchase_step = 1 if po.status == LoanOrder.Status.RECEIVED else (
            2 if po.status == LoanOrder.Status.DISPATCHED else 3
        )

    purchase_steps = [
        (1, 'অর্ডার গৃহীত'),
        (2, 'বই পাঠানো হয়েছে'),
        (3, 'ডেলিভারি সম্পন্ন'),
    ]

    return render(request, 'accounts/profile.html', {
        'active_tab': active_tab,
        'active_loan': active_loan,
        'active_loan_step': active_loan_step,
        'active_loan_purchased_items': active_loan_purchased_items,
        'active_purchase_orders': active_purchase_orders,
        'purchase_steps': purchase_steps,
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
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    action = request.POST.get('action', 'upload')
    user = request.user

    if action == 'remove':
        if user.profile_image:
            user.profile_image.delete(save=False)
            user.profile_image = None
            user.save(update_fields=['profile_image'])
            messages.info(request, 'প্রোফাইল ছবি সরানো হয়েছে।')
        if is_ajax:
            return JsonResponse({'ok': True, 'avatar_url': '', 'message_bn': 'প্রোফাইল ছবি সরানো হয়েছে।'})
        return redirect('accounts:profile')

    uploaded = request.FILES.get('profile_image')
    if not uploaded:
        msg = 'অনুগ্রহ করে একটি ছবি নির্বাচন করুন।'
        if is_ajax:
            return JsonResponse({'ok': False, 'message_bn': msg}, status=400)
        messages.warning(request, msg)
        return redirect('accounts:profile')

    try:
        processed = process_avatar_image(uploaded, max_mb=MAX_AVATAR_UPLOAD_MB)
    except ValidationError as exc:
        err_msg = exc.messages[0]
        if is_ajax:
            return JsonResponse({'ok': False, 'message_bn': err_msg}, status=400)
        messages.warning(request, err_msg)
        return redirect('accounts:profile')

    if user.profile_image:
        user.profile_image.delete(save=False)
    user.profile_image.save(processed.name, processed, save=True)
    size_kb = max(1, round(len(processed) / 1024))
    success_msg = 'আপনার প্রোফাইল ছবি সফলভাবে অপ্টিমাইজ ও হালনাগাদ হয়েছে।'
    messages.success(request, success_msg)
    if is_ajax:
        return JsonResponse({
            'ok': True,
            'avatar_url': user.get_avatar_url(),
            'size_kb': size_kb,
            'message_bn': success_msg,
        })
    return redirect('accounts:profile')


@login_required
@require_POST
def profile_update_info_view(request):
    user = request.user
    next_url = _get_safe_next_url(request, default='/profile/?tab=account')
    full_name = (request.POST.get('full_name_bn') or '').strip()
    phone = (request.POST.get('phone') or '').strip()
    district = (request.POST.get('district_bn') or user.district_bn or 'ঢাকা').strip()

    if not full_name:
        messages.warning(request, 'অনুগ্রহ করে আপনার পূর্ণ নাম লিখুন।')
        return redirect(next_url)

    user.full_name_bn = full_name
    if phone:
        norm = normalize_bd_phone(phone) or phone
        from django.contrib.auth import get_user_model
        UserModel = get_user_model()
        if UserModel.objects.filter(phone=norm).exclude(pk=user.pk).exists():
            messages.warning(request, 'এই মোবাইল নম্বরটি অন্য একটি অ্যাকাউন্টে ব্যবহৃত হয়েছে।')
            return redirect(next_url)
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
    return redirect(next_url)


@login_required
@require_POST
def profile_address_add_view(request):
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    division = (request.POST.get('division_bn') or 'ঢাকা').strip()
    district = (request.POST.get('district_bn') or 'ঢাকা').strip()
    area = (request.POST.get('area_bn') or '').strip()
    line = (request.POST.get('address_line_bn') or '').strip()
    phone = (request.POST.get('phone') or request.user.phone or '').strip()
    raw_label = (request.POST.get('label_bn') or '').strip()
    label = raw_label or (f'{area} ({district})' if area else 'বাসা')

    if not area or not line or not phone:
        msg = 'অনুগ্রহ করে ফোন নম্বর, থানা/এলাকা এবং বিস্তারিত ঠিকানা লিখুন।'
        if is_ajax:
            return JsonResponse({'ok': False, 'message_bn': msg}, status=400)
        messages.warning(request, msg)
        return redirect(_get_safe_next_url(request, default='/profile/?tab=account'))

    try:
        addr = DeliveryAddress.objects.create(
            user=request.user,
            label_bn=label,
            division_bn=division if division in BANGLADESH_DIVISIONS else 'ঢাকা',
            district_bn=district if district in BANGLADESH_DISTRICTS else 'ঢাকা',
            area_bn=area,
            address_line_bn=line,
            phone=phone,
        )
        if is_ajax:
            return JsonResponse({
                'ok': True,
                'message_bn': 'নতুন ঠিকানা যোগ করা হয়েছে।',
                'count': DeliveryAddress.objects.filter(user=request.user).count(),
                'address': {
                    'id': addr.id,
                    'label_bn': addr.label_bn,
                    'district_bn': addr.district_bn,
                    'area_bn': addr.area_bn,
                    'address_line_bn': addr.address_line_bn,
                    'phone': addr.phone,
                    'is_default': addr.is_default,
                    'delete_url': reverse('accounts:address_delete', kwargs={'addr_id': addr.id}),
                },
            })
        messages.success(request, 'নতুন ঠিকানা সংরক্ষণ করা হয়েছে।')
    except ValidationError as exc:
        err_msg = exc.messages[0]
        if is_ajax:
            return JsonResponse({'ok': False, 'message_bn': err_msg}, status=400)
        messages.warning(request, err_msg)
    return redirect(_get_safe_next_url(request, default='/profile/?tab=account'))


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
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    addr = get_object_or_404(DeliveryAddress, pk=addr_id, user=request.user)
    was_default = addr.is_default
    addr.delete()
    new_default_id = None
    remaining_qs = DeliveryAddress.objects.filter(user=request.user)
    if was_default:
        first_remaining = remaining_qs.first()
        if first_remaining:
            first_remaining.is_default = True
            first_remaining.save()
            new_default_id = first_remaining.id
    else:
        cur_default = remaining_qs.filter(is_default=True).first()
        new_default_id = cur_default.id if cur_default else None

    if is_ajax:
        return JsonResponse({
            'ok': True,
            'message_bn': 'ঠিকানাটি মুছে ফেলা হয়েছে।',
            'deleted_id': addr_id,
            'remaining_count': remaining_qs.count(),
            'new_default_id': new_default_id,
        })
    messages.info(request, 'ঠিকানাটি মুছে ফেলা হয়েছে।')
    return redirect(_get_safe_next_url(request, default='/profile/?tab=account'))
