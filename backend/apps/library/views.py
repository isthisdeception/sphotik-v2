"""
SPHOTIK (স্ফটিক) — Library Views & JSON APIs
Homepage (/), Filterable Catalog (/catalog/), Book Detail (/books/<slug>/),
Live Search API (/api/search/), and SavedBook Toggle API (/api/saved/toggle/<id>/).
"""

from django.contrib import messages
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from apps.core.templatetags.sphotik_tags import first_initial, format_bdt, to_bn
from apps.library.models import Author, Book, BookRequest, Category, Publisher, SavedBook
from apps.library.search import search_authors, search_books, search_categories, search_publishers

HERO_SLUGS = ('jodyopi-amar-guru', 'chilekothar-sepai', 'ekattorer-dinguli')


def _get_donor_totals():
    """Return (donor_count, donated_books_count) from public Donor records."""
    try:
        from django.db.models import Sum
        from apps.donations.models import Donor

        qs = Donor.objects.filter(is_public=True)
        return qs.count(), (qs.aggregate(total=Sum('books_donated_count'))['total'] or 0)
    except Exception:
        return 0, 0


def home_view(request):
    categories = list(Category.objects.all())
    total_books = Book.objects.count()

    # Hero 3-book showcase (preserve curated order, fall back to top 3 books)
    hero_lookup = {
        b.slug: b
        for b in Book.objects.select_related('category', 'author', 'publisher').filter(slug__in=HERO_SLUGS)
    }
    hero_books = [hero_lookup[s] for s in HERO_SLUGS if s in hero_lookup]
    if len(hero_books) < 3:
        extra = list(
            Book.objects.select_related('category', 'author', 'publisher')
            .exclude(id__in=[b.id for b in hero_books])[: 3 - len(hero_books)]
        )
        hero_books.extend(extra)

    featured_books = list(
        Book.objects.select_related('category', 'author', 'publisher').filter(is_featured=True).order_by('id')[:10]
    )
    if len(featured_books) < 10:
        more = list(
            Book.objects.select_related('category', 'author', 'publisher')
            .exclude(id__in=[b.id for b in featured_books])
            .order_by('id')[: 10 - len(featured_books)]
        )
        featured_books.extend(more)

    donor_count, donated_books_count = _get_donor_totals()

    return render(request, 'library/home.html', {
        'hero_books': hero_books,
        'categories': categories,
        'featured_books': featured_books,
        'total_books': total_books,
        'donor_count': donor_count,
        'donated_books_count': donated_books_count,
    })


def _render_catalog(request, forced_author=None, forced_publisher=None):
    from apps.core.models import is_book_purchase_enabled

    query = (request.GET.get('q') or '').strip()
    selected_categories = [
        slug.strip() for slug in request.GET.getlist('category') if slug.strip() and slug.strip() != 'all'
    ]
    author_slug = forced_author.slug if forced_author else (request.GET.get('author') or '').strip()
    publisher_slug = forced_publisher.slug if forced_publisher else (request.GET.get('publisher') or '').strip()
    available_only = request.GET.get('available') in ('1', 'true', 'on')
    buyable_only = (request.GET.get('buyable') in ('1', 'true', 'on')) and is_book_purchase_enabled()
    sort = request.GET.get('sort') or 'newest'
    if sort not in ('newest', 'price_asc', 'price_desc'):
        sort = 'newest'

    categories = list(Category.objects.all())
    authors = list(Author.objects.all())
    publishers = list(Publisher.objects.all())

    valid_slugs = {c.slug for c in categories}
    selected_categories = [s for s in selected_categories if s in valid_slugs]

    selected_author_obj = forced_author or (
        next((a for a in authors if a.slug == author_slug), None) if author_slug else None
    )
    selected_publisher_obj = forced_publisher or (
        next((p for p in publishers if p.slug == publisher_slug), None) if publisher_slug else None
    )

    all_books = search_books(
        query=query,
        category_slugs=selected_categories,
        author_slug=selected_author_obj.slug if selected_author_obj else None,
        publisher_slug=selected_publisher_obj.slug if selected_publisher_obj else None,
        available_only=available_only,
        buyable_only=buyable_only,
        sort=sort,
    )

    total_books_count = len(all_books)
    paginator = Paginator(all_books, 16)
    page_obj = paginator.get_page(request.GET.get('page'))
    books = list(page_obj.object_list)
    page_range = list(
        paginator.get_elided_page_range(page_obj.number, on_each_side=1, on_ends=1)
    ) if paginator.num_pages > 1 else []

    query_params = request.GET.copy()
    query_params.pop('page', None)
    base_query = query_params.urlencode()

    selected_category_objs = [c for c in categories if c.slug in selected_categories]
    has_active_filters = bool(
        query
        or selected_categories
        or selected_author_obj
        or selected_publisher_obj
        or available_only
        or buyable_only
    )

    return render(request, 'library/catalog.html', {
        'books': books,
        'total_books_count': total_books_count,
        'page_obj': page_obj,
        'page_range': page_range,
        'ellipsis': paginator.ELLIPSIS,
        'base_query': base_query,
        'categories': categories,
        'authors': authors,
        'publishers': publishers,
        'query': query,
        'selected_categories': selected_categories,
        'selected_category_objs': selected_category_objs,
        'selected_author_obj': selected_author_obj,
        'selected_publisher_obj': selected_publisher_obj,
        'available_only': available_only,
        'buyable_only': buyable_only,
        'sort': sort,
        'has_active_filters': has_active_filters,
    })


def catalog_view(request):
    return _render_catalog(request)


def author_detail_view(request, slug):
    author = get_object_or_404(Author, slug=slug)
    return _render_catalog(request, forced_author=author)


def publisher_detail_view(request, slug):
    publisher = get_object_or_404(Publisher, slug=slug)
    return _render_catalog(request, forced_publisher=publisher)


def book_detail_view(request, slug):
    book = get_object_or_404(Book.objects.select_related('category', 'author', 'publisher'), slug=slug)

    is_saved = False
    if request.user.is_authenticated:
        is_saved = SavedBook.objects.filter(user=request.user, book=book).exists()

    same_cat = list(
        Book.objects.select_related('category', 'author', 'publisher')
        .filter(category=book.category)
        .exclude(id=book.id)
        .order_by('id')[:4]
    )
    if len(same_cat) < 4:
        others = list(
            Book.objects.select_related('category', 'author', 'publisher')
            .exclude(id__in=[book.id] + [b.id for b in same_cat])
            .order_by('id')[: 4 - len(same_cat)]
        )
        related_books = same_cat + others
    else:
        related_books = same_cat

    return render(request, 'library/book_detail.html', {
        'book': book,
        'is_saved': is_saved,
        'related_books': related_books,
    })


@require_GET
def api_search_view(request):
    query = (request.GET.get('q') or '').strip()
    try:
        limit = min(12, max(1, int(request.GET.get('limit', 6))))
    except (ValueError, TypeError):
        limit = 6

    if not query:
        return JsonResponse({'query': '', 'authors': [], 'publishers': [], 'categories': [], 'results': []})

    author_matches = search_authors(query=query, limit=3)
    publisher_matches = search_publishers(query=query, limit=3)
    category_matches = search_categories(query=query, limit=2)
    matches = search_books(query=query, limit=limit)

    authors_payload = [
        {
            'id': a.id,
            'slug': a.slug,
            'name_bn': a.name_bn,
            'initial': first_initial(a.name_bn),
            'books_count': getattr(a, '_books_count', 0),
            'books_count_bn': to_bn(getattr(a, '_books_count', 0)),
            'url': reverse('library:author_detail', kwargs={'slug': a.slug}),
        }
        for a in author_matches
    ]
    publishers_payload = [
        {
            'id': p.id,
            'slug': p.slug,
            'name_bn': p.name_bn,
            'books_count': getattr(p, '_books_count', 0),
            'books_count_bn': to_bn(getattr(p, '_books_count', 0)),
            'url': reverse('library:publisher_detail', kwargs={'slug': p.slug}),
        }
        for p in publisher_matches
    ]
    categories_payload = [
        {
            'id': c.id,
            'slug': c.slug,
            'name_bn': c.name_bn,
            'url': f"{reverse('library:catalog')}?category={c.slug}",
        }
        for c in category_matches
    ]
    results = [
        {
            'id': b.id,
            'slug': b.slug,
            'title_bn': b.title_bn,
            'author_bn': b.author_bn,
            'category_bn': b.category.name_bn,
            'mrp': b.mrp,
            'mrp_bn': format_bdt(b.mrp),
            'available_copies': b.available_copies,
            'available_copies_bn': to_bn(b.available_copies),
            'is_available': b.is_available,
            'cover_palette': b.cover_palette,
            'cover_url': b.get_cover_url(),
            'url': reverse('library:book_detail', kwargs={'slug': b.slug}),
        }
        for b in matches
    ]
    return JsonResponse({
        'query': query,
        'authors': authors_payload,
        'publishers': publishers_payload,
        'categories': categories_payload,
        'results': results,
    })


@require_POST
def api_toggle_saved_view(request, book_id):
    if not request.user.is_authenticated:
        return JsonResponse(
            {
                'ok': False,
                'code': 'LOGIN_REQUIRED',
                'message_bn': 'বই সংরক্ষণ করতে আগে লগইন করুন।',
                'login_url': reverse('accounts:login'),
            },
            status=401,
        )

    book = get_object_or_404(Book, id=book_id)
    existing = SavedBook.objects.filter(user=request.user, book=book)
    if existing.exists():
        existing.delete()
        return JsonResponse({
            'ok': True,
            'saved': False,
            'message_bn': 'বইটি সংরক্ষিত তালিকা থেকে সরানো হয়েছে।',
        })

    SavedBook.objects.create(user=request.user, book=book)
    return JsonResponse({
        'ok': True,
        'saved': True,
        'message_bn': 'বইটি সংরক্ষিত তালিকায় যুক্ত হয়েছে।',
    })


def book_request_view(request):
    """Single-column book request form with live catalog duplicate detection."""
    prefill_title = (request.GET.get('title') or '').strip()
    form_error = ''

    if request.method == 'POST':
        title = (request.POST.get('title_bn') or '').strip()
        author = (request.POST.get('author_bn') or '').strip()
        publisher = (request.POST.get('publisher_bn') or '').strip()
        note = (request.POST.get('note_bn') or '').strip()

        if not title or not author:
            form_error = 'অনুগ্রহ করে বইয়ের নাম এবং লেখকের নাম লিখুন।'
            prefill_title = title
        else:
            BookRequest.objects.create(
                user=request.user if request.user.is_authenticated else None,
                title_bn=title,
                author_bn=author,
                publisher_bn=publisher,
                note_bn=note,
                status=BookRequest.Status.RECEIVED,
            )
            messages.success(request, 'আপনার বইয়ের অনুরোধটি সফলভাবে জমা হয়েছে।')
            return redirect('library:request_book')

    if request.user.is_authenticated:
        submitted_requests = list(BookRequest.objects.filter(user=request.user)[:20])
    else:
        submitted_requests = list(BookRequest.objects.all()[:10])

    return render(request, 'library/request.html', {
        'prefill_title': prefill_title,
        'form_error': form_error,
        'submitted_requests': submitted_requests,
    })
