"""
SPHOTIK (স্ফটিক) — Donor Leaderboard & Donated Books Modal API
"""

from django.db.models import Count, Q, Sum
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.http import require_GET

from apps.core.templatetags.sphotik_tags import first_initial, format_date_bn, to_bn
from apps.donations.models import DonatedBook, Donor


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
