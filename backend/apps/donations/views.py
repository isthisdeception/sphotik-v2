"""
SPHOTIK (স্ফটিক) — Custom Book Donor Leaderboard, Photo Gallery Modal API & Direct Donation Form
Note: Donor.phone and Donor.private_admin_note are strictly PRIVATE and never exposed publicly.
"""

from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Sum
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET

from apps.accounts.models import User, normalize_bd_phone
from apps.core.constants import BANGLADESH_DISTRICTS
from apps.core.templatetags.sphotik_tags import first_initial, format_date_bn, to_bn
from apps.donations.models import Donor
from apps.memberships.models import MembershipApplication


def leaderboard_view(request):
    base_qs = Donor.objects.filter(is_public=True)

    # 2-stat summary (retained in context if needed)
    total_donors = base_qs.count()
    total_books = base_qs.aggregate(total=Sum('books_donated_count'))['total'] or 0

    donors_qs = (
        base_qs.select_related('user')
        .annotate(photos_count=Count('photos', distinct=True))
        .order_by('-books_donated_count', '-joined_date', 'id')
    )

    paginator = Paginator(donors_qs, 10)
    page_obj = paginator.get_page(request.GET.get('page'))
    donors = list(page_obj.object_list)

    start_rank = page_obj.start_index() if donors else 1
    for idx, donor in enumerate(donors):
        donor.rank = start_rank + idx

    page_range = list(
        paginator.get_elided_page_range(page_obj.number, on_each_side=1, on_ends=1)
    ) if paginator.num_pages > 1 else []

    return render(request, 'donations/leaderboard.html', {
        'donors': donors,
        'page_obj': page_obj,
        'page_range': page_range,
        'ellipsis': paginator.ELLIPSIS,
        'total_donors': total_donors,
        'total_books': total_books,
    })


@require_GET
def api_donor_books_view(request, donor_id):
    """
    Public JSON endpoint for a donor's summary, public description, and uploaded book photos.
    NEVER exposes donor.phone or donor.private_admin_note.
    """
    donor = get_object_or_404(
        Donor.objects.select_related('user').prefetch_related('photos').filter(is_public=True),
        pk=donor_id,
    )
    photos = list(donor.photos.all())

    return JsonResponse({
        'donor': {
            'id': donor.id,
            'name_bn': donor.display_name_bn,
            'location_bn': donor.district_bn,
            'district_bn': donor.district_bn,
            'joined_date_bn': format_date_bn(donor.joined_date),
            'avatar_url': donor.resolved_avatar_url,
            'initial': first_initial(donor.display_name_bn),
            'total_books': donor.books_donated_count,
            'total_books_bn': to_bn(donor.books_donated_count),
            'public_description_bn': donor.public_description_bn or '',
        },
        'photos': [
            {
                'id': p.id,
                'image_url': p.image.url if p.image else '',
                'caption_bn': p.caption_bn or '',
            }
            for p in photos
            if p.image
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
