"""
SPHOTIK (স্ফটিক) — Minimal Membership Application Views (/membership/)
Single minimal form supporting:
- Basic contact: Name, Phone, optional WhatsApp
- Dropdown: Book Donation ('donate') vs. Money ('fund')
  * Book Donation -> 2 radio buttons ('already_donated' / 'want_to_donate')
  * Money -> 5 presets (৳300–৳2,500) + custom amount + Send Money info + Transaction ID
Saved directly to the backend for admin verification.
"""

import re

from django.conf import settings
from django.contrib import messages
from django.db import transaction
from django.shortcuts import redirect, render

from apps.accounts.models import User, normalize_bd_phone
from apps.core.constants import BANGLADESH_DISTRICTS
from apps.core.models import get_active_payment_methods
from apps.memberships.models import MembershipApplication

_BN_TO_EN = str.maketrans('০১২৩৪৫৬৭৮৯', '0123456789')
FUND_PRESETS = (300, 500, 1000, 1500, 2500)


def _parse_int(raw: str) -> int:
    digits = re.sub(r'[^0-9]', '', str(raw or '').translate(_BN_TO_EN))
    return int(digits) if digits else 0


def membership_view(request):
    query_mode = request.GET.get('mode', '').strip()
    initial_path = query_mode if query_mode in ('donate', 'fund') else ''

    pending_app = None
    if request.user.is_authenticated and not request.user.is_active_member:
        pending_app = (
            MembershipApplication.objects.filter(
                user=request.user,
                status=MembershipApplication.Status.PENDING,
            )
            .first()
        )
    elif not request.user.is_authenticated:
        submitted_code = (request.GET.get('submitted') or '').strip()
        session_code = request.session.get('last_membership_app_code', '')
        if submitted_code and submitted_code == session_code:
            pending_app = MembershipApplication.objects.filter(
                application_code=submitted_code,
            ).first()

    payment_methods = get_active_payment_methods()
    default_payment_method = payment_methods[0]['id'] if payment_methods else ''

    form_error = ''
    form_data = {
        'full_name_bn': request.user.full_name_bn if request.user.is_authenticated else '',
        'phone': (request.user.phone or '') if request.user.is_authenticated else '',
        'whatsapp_number': '',
        'path': initial_path,
        'book_donation_status': '',
        'district_bn': (request.user.district_bn or 'ঢাকা') if request.user.is_authenticated else 'ঢাকা',
        'thana_bn': '',
        'address_bn': '',
        'fund_amount_bdt': '',
        'custom_amount': '',
        'payment_method': default_payment_method,
        'transaction_id': '',
        'non_refundable_accepted': False,
    }

    if request.method == 'POST':
        if request.user.is_authenticated and request.user.is_active_member:
            messages.info(request, 'আপনি ইতিমধ্যেই স্ফটিক-এর সক্রিয় সদস্য।')
            return redirect('memberships:membership')

        if request.user.is_authenticated and pending_app:
            messages.info(request, 'আপনার একটি আবেদন ইতিমধ্যেই যাচাইকরণ অপেক্ষমাণ রয়েছে।')
            return redirect('memberships:membership')

        form_data = {
            'full_name_bn': (request.POST.get('full_name_bn') or '').strip(),
            'phone': (request.POST.get('phone') or '').strip(),
            'whatsapp_number': (request.POST.get('whatsapp_number') or '').strip(),
            'path': (request.POST.get('path') or '').strip(),
            'book_donation_status': (request.POST.get('book_donation_status') or '').strip(),
            'district_bn': (request.POST.get('district_bn') or 'ঢাকা').strip(),
            'thana_bn': (request.POST.get('thana_bn') or '').strip(),
            'address_bn': (request.POST.get('address_bn') or '').strip(),
            'fund_amount_bdt': (request.POST.get('fund_amount_bdt') or '').strip(),
            'custom_amount': (request.POST.get('custom_amount') or '').strip(),
            'payment_method': (request.POST.get('payment_method') or default_payment_method).strip(),
            'transaction_id': (request.POST.get('transaction_id') or '').strip(),
            'non_refundable_accepted': request.POST.get('non_refundable_accepted') in ('1', 'on', 'true'),
        }

        form_error, created_app = _handle_membership_submission(request, form_data, payment_methods)
        if created_app:
            messages.success(request, 'আপনার সদস্যপদের আবেদনটি গৃহীত হয়েছে। যাচাইয়ের পর জানানো হবে।')
            if request.user.is_authenticated:
                return redirect('memberships:membership')
            request.session['last_membership_app_code'] = created_app.application_code
            return redirect(f'{request.path}?submitted={created_app.application_code}')

    return render(request, 'memberships/membership.html', {
        'pending_app': pending_app,
        'payment_methods': payment_methods,
        'districts': BANGLADESH_DISTRICTS,
        'fund_presets': FUND_PRESETS,
        'form_error': form_error,
        'form_data': form_data,
    })


def _handle_membership_submission(request, data, payment_methods):
    full_name = data['full_name_bn']
    phone = data['phone']
    whatsapp = data['whatsapp_number']
    path = data['path']

    if not full_name:
        return 'অনুগ্রহ করে আপনার নাম লিখুন।', None
    if not phone:
        return 'অনুগ্রহ করে আপনার ফোন নম্বর লিখুন।', None
    if path not in (MembershipApplication.Path.DONATE, MembershipApplication.Path.FUND):
        return 'অনুগ্রহ করে সদস্য হওয়ার মাধ্যম নির্বাচন করুন।', None
    if not data.get('non_refundable_accepted'):
        return 'আবেদন জমা দিতে অনুগ্রহ করে নিয়মাবলিতে সম্মতি (চেকবক্স) দিন।', None

    normalized_phone = normalize_bd_phone(phone) or phone
    normalized_whatsapp = (normalize_bd_phone(whatsapp) or whatsapp) if whatsapp else ''
    applicant_user = request.user if request.user.is_authenticated else None

    if path == MembershipApplication.Path.DONATE:
        donation_status = data['book_donation_status']
        valid_statuses = (
            MembershipApplication.BookDonationStatus.ALREADY_DONATED,
            MembershipApplication.BookDonationStatus.WANT_TO_DONATE,
        )
        if donation_status not in valid_statuses:
            return 'অনুগ্রহ করে বই ডোনেশনের অবস্থা নির্বাচন করুন।', None

        district_bn = ''
        thana_bn = ''
        address_bn = ''
        if donation_status == MembershipApplication.BookDonationStatus.WANT_TO_DONATE:
            district_bn = data['district_bn'] if data['district_bn'] in BANGLADESH_DISTRICTS else ''
            thana_bn = data['thana_bn']
            address_bn = data['address_bn']
            if not district_bn or not thana_bn or not address_bn:
                return 'বই ডোনেট করার জন্য অনুগ্রহ করে জেলা, থানা এবং বিস্তারিত ঠিকানা লিখুন।', None

        with transaction.atomic():
            app = MembershipApplication.objects.create(
                user=applicant_user,
                path=MembershipApplication.Path.DONATE,
                status=MembershipApplication.Status.PENDING,
                full_name_bn=full_name,
                phone=normalized_phone,
                whatsapp_number=normalized_whatsapp,
                book_donation_status=donation_status,
                district_bn=district_bn or 'ঢাকা',
                thana_bn=thana_bn,
                address_bn=address_bn,
                non_refundable_accepted=True,
            )
            if applicant_user is not None:
                applicant_user.membership_status = User.MembershipStatus.PENDING
                applicant_user.membership_path = User.MembershipPath.DONATE
                if not applicant_user.full_name_bn:
                    applicant_user.full_name_bn = full_name
                if not applicant_user.phone:
                    applicant_user.phone = normalized_phone
                applicant_user.save(update_fields=['membership_status', 'membership_path', 'full_name_bn', 'phone'])
        return '', app

    # Path 2: Money / Fund
    min_fund = settings.SPHOTIK_RULES.get('MIN_FUND_BDT', 300)
    raw_amount = data['custom_amount'] or data['fund_amount_bdt']
    amount = _parse_int(raw_amount)
    if amount < min_fund:
        return 'অনুগ্রহ করে সর্বনিম্ন ৳300 বা তার বেশি একটি পরিমাণ নির্বাচন করুন অথবা লিখুন।', None

    valid_methods = {m['id'] for m in payment_methods}
    fallback_method = payment_methods[0]['id'] if payment_methods else ''
    payment_method = data['payment_method'] if data['payment_method'] in valid_methods else fallback_method

    trx_id = data['transaction_id'].upper()
    if not trx_id:
        return 'অনুগ্রহ করে সেন্ড মানি করার পর Transaction ID লিখুন।', None

    with transaction.atomic():
        app = MembershipApplication.objects.create(
            user=applicant_user,
            path=MembershipApplication.Path.FUND,
            status=MembershipApplication.Status.PENDING,
            full_name_bn=full_name,
            phone=normalized_phone,
            whatsapp_number=normalized_whatsapp,
            fund_amount_bdt=amount,
            payment_method=payment_method,
            sender_phone=normalized_phone,
            transaction_id=trx_id,
            non_refundable_accepted=True,
        )
        if applicant_user is not None:
            applicant_user.membership_status = User.MembershipStatus.PENDING
            applicant_user.membership_path = User.MembershipPath.FUND
            if not applicant_user.full_name_bn:
                applicant_user.full_name_bn = full_name
            if not applicant_user.phone:
                applicant_user.phone = normalized_phone
            applicant_user.save(update_fields=['membership_status', 'membership_path', 'full_name_bn', 'phone'])

    return '', app
