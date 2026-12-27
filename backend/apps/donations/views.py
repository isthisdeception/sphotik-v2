"""
SPHOTIK (স্ফটিক) — Donor Leaderboard & Donated Books Modal API
"""

from django.contrib import messages
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET

from apps.accounts.models import User, normalize_bd_phone
from apps.core.constants import BANGLADESH_DISTRICTS
from apps.core.templatetags.sphotik_tags import first_initial, format_date_bn, to_bn
from apps.donations.models import DonatedBook, Donor
from apps.memberships.models import MembershipApplication


def leaderboard_view(request):
    query = (request.GET.get('q') or '').strip()
    district = (request.GET.get('district') or 'all').strip()
    sort = (request.GET.get('sort') or 'most_books').strip()
    if sort not in ('most_books', 'recent'):
        sort = 'most_books'

    base_qs = Donor.objects.filter(is_public=True)

    # Dynamic 3-stat summary computed across all public donors
    total_donors = base_qs.count()
    total_books = DonatedBook.objects.filter(donor__is_public=True).count()
    active_districts = list(
        base_qs.values_list('district_bn', flat=True).distinct().order_by('district_bn')
    )
    total_districts = len(active_districts)

    donors_qs = base_qs.select_related('user').annotate(
        total_books=Count('donated_books', distinct=True),
        total_value=Sum('donated_books__mrp'),
    )

    if district and district != 'all':
        donors_qs = donors_qs.filter(district_bn=district)

    if query:
        donors_qs = donors_qs.filter(
            Q(display_name_bn__icontains=query)
            | Q(district_bn__icontains=query)
            | Q(donated_books__title_bn__icontains=query)
            | Q(donated_books__author_bn__icontains=query)
        ).distinct()

    if sort == 'recent':
        donors_qs = donors_qs.order_by('-joined_date', '-id')
    else:
        donors_qs = donors_qs.order_by('-total_books', '-total_value', 'id')

    donors = list(donors_qs)

    return render(request, 'donations/leaderboard.html', {
        'donors': donors,
        'total_donors': total_donors,
        'total_books': total_books,
        'total_districts': total_districts,
        'active_districts': active_districts,
        'query': query,
        'selected_district': district,
        'sort': sort,
    })


@require_GET
def api_donor_books_view(request, donor_id):
    donor = get_object_or_404(
        Donor.objects.select_related('user').filter(is_public=True),
        pk=donor_id,
    )
    books = list(donor.donated_books.select_related('linked_book').all())

    return JsonResponse({
        'donor': {
            'id': donor.id,
            'name_bn': donor.display_name_bn,
            'district_bn': donor.district_bn,
            'joined_date_bn': format_date_bn(donor.joined_date),
            'avatar_url': donor.resolved_avatar_url,
            'initial': first_initial(donor.display_name_bn),
            'total_books': len(books),
            'total_books_bn': to_bn(len(books)),
        },
        'books': [
            {
                'id': b.id,
                'title_bn': b.title_bn,
                'author_bn': b.author_bn,
                'mrp': b.mrp,
                'condition_bn': b.condition_bn,
                'donated_date_bn': format_date_bn(b.donated_date),
                'cover_palette': b.cover_palette,
                'cover_image_url': b.get_cover_url(),
                'book_url': (
                    reverse('library:book_detail', kwargs={'slug': b.linked_book.slug})
                    if b.linked_book_id
                    else ''
                ),
            }
            for b in books
        ],
    })


def donate_apply_view(request):
    """Direct minimal Book Donation form (/donate/apply/) that saves into MembershipApplication."""
    submitted_app = None
    submitted_code = (request.GET.get('submitted') or '').strip()
    session_code = request.session.get('last_donate_app_code', '')
    if submitted_code and submitted_code == session_code:
        submitted_app = MembershipApplication.objects.filter(application_code=submitted_code).first()

    form_error = ''
    form_data = {
        'full_name_bn': request.user.full_name_bn if request.user.is_authenticated else '',
        'phone': (request.user.phone or '') if request.user.is_authenticated else '',
        'whatsapp_number': '',
        'district_bn': (request.user.district_bn or 'ঢাকা') if request.user.is_authenticated else 'ঢাকা',
        'thana_bn': '',
        'address_bn': '',
    }

    if request.method == 'POST':
        form_data = {
            'full_name_bn': (request.POST.get('full_name_bn') or '').strip(),
            'phone': (request.POST.get('phone') or '').strip(),
            'whatsapp_number': (request.POST.get('whatsapp_number') or '').strip(),
            'district_bn': (request.POST.get('district_bn') or 'ঢাকা').strip(),
            'thana_bn': (request.POST.get('thana_bn') or '').strip(),
            'address_bn': (request.POST.get('address_bn') or '').strip(),
        }

        full_name = form_data['full_name_bn']
        phone = form_data['phone']
        whatsapp = form_data['whatsapp_number']
        district = form_data['district_bn'] if form_data['district_bn'] in BANGLADESH_DISTRICTS else ''
        thana = form_data['thana_bn']
        address = form_data['address_bn']

        if not full_name:
            form_error = 'অনুগ্রহ করে আপনার নাম লিখুন।'
        elif not phone:
            form_error = 'অনুগ্রহ করে আপনার ফোন নম্বর লিখুন।'
        elif not district or not thana or not address:
            form_error = 'অনুগ্রহ করে জেলা, থানা এবং বিস্তারিত ঠিকানা লিখুন।'
        else:
            norm_phone = normalize_bd_phone(phone) or phone
            norm_wa = (normalize_bd_phone(whatsapp) or whatsapp) if whatsapp else ''
            applicant_user = request.user if request.user.is_authenticated else None

            with transaction.atomic():
                app = MembershipApplication.objects.create(
                    user=applicant_user,
                    path=MembershipApplication.Path.DONATE,
                    book_donation_status=MembershipApplication.BookDonationStatus.WANT_TO_DONATE,
                    status=MembershipApplication.Status.PENDING,
                    full_name_bn=full_name,
                    phone=norm_phone,
                    whatsapp_number=norm_wa,
                    district_bn=district,
                    thana_bn=thana,
                    address_bn=address,
                    non_refundable_accepted=True,
                )
                if applicant_user is not None and applicant_user.membership_status == User.MembershipStatus.NONE:
                    applicant_user.membership_status = User.MembershipStatus.PENDING
                    applicant_user.membership_path = User.MembershipPath.DONATE
                    if not applicant_user.full_name_bn:
                        applicant_user.full_name_bn = full_name
                    if not applicant_user.phone:
                        applicant_user.phone = norm_phone
                    applicant_user.save(update_fields=['membership_status', 'membership_path', 'full_name_bn', 'phone'])

            request.session['last_donate_app_code'] = app.application_code
            messages.success(request, 'আপনার বই ডোনেশনের আবেদনটি গৃহীত হয়েছে। আমাদের টিম শীঘ্রই যোগাযোগ করবে।')
            return redirect(f"{reverse('donations:donate_apply')}?submitted={app.application_code}")

    return render(request, 'donations/donate_apply.html', {
        'submitted_app': submitted_app,
        'districts': BANGLADESH_DISTRICTS,
        'form_error': form_error,
        'form_data': form_data,
    })
