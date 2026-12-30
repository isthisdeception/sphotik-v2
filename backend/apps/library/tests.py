from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.library.models import Book, Category, SavedBook
from apps.library.search import search_books


class LibraryStep3Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_sphotik', verbosity=0)

    def test_seed_is_idempotent_and_populates_exact_counts(self):
        self.assertEqual(Category.objects.count(), 8)
        self.assertEqual(Book.objects.count(), 20)
        # Running seed again should not duplicate records
        call_command('seed_sphotik', verbosity=0)
        self.assertEqual(Category.objects.count(), 8)
        self.assertEqual(Book.objects.count(), 20)

    def test_book_computed_sale_price_and_availability(self):
        guru = Book.objects.get(slug='jodyopi-amar-guru')
        self.assertEqual(guru.sale_price, 256)  # 320 * 0.80
        self.assertTrue(guru.is_available)

        putul = Book.objects.get(slug='putulnacher-itikotha')
        self.assertFalse(putul.is_available)

    def test_bangla_english_and_banglish_fuzzy_search(self):
        cases = [
            ('যদ্যপি আমার গুরু', 'jodyopi-amar-guru'),
            ('jodyopi', 'jodyopi-amar-guru'),
            ('joddyopi', 'jodyopi-amar-guru'),
            ('ahmad sofa', 'jodyopi-amar-guru'),
            ('ahmed chofa', 'jodyopi-amar-guru'),
            ('1984', 'nineteen-eighty-four-bn'),
            ('১৯৮৪', 'nineteen-eighty-four-bn'),
            ('chilekothar', 'chilekothar-sepai'),
            ('padma nadir', 'padma-nadir-majhi'),
            ('sapiens', 'sapiens-bn'),
        ]
        for query, expected_slug in cases:
            results = search_books(query)
            self.assertGreater(len(results), 0, f'No results for query: {query}')
            self.assertEqual(
                results[0].slug,
                expected_slug,
                f'Expected {expected_slug} for "{query}", got {results[0].slug}',
            )

    def test_search_filters_and_sorting(self):
        avail = search_books('', available_only=True)
        self.assertTrue(all(b.available_copies > 0 for b in avail))
        self.assertEqual(len(avail), 18)  # 2 books have 0 available copies

        buyable = search_books('', buyable_only=True)
        self.assertTrue(all(b.can_buy_new for b in buyable))
        self.assertEqual(len(buyable), 18)  # 2 books are borrow-only

        asc = search_books('', sort='price_asc')
        self.assertLessEqual(asc[0].mrp, asc[-1].mrp)

        desc = search_books('', sort='price_desc')
        self.assertGreaterEqual(desc[0].mrp, desc[-1].mrp)

    def test_homepage_catalog_and_book_detail_views(self):
        # Homepage
        r_home = self.client.get(reverse('library:home'))
        self.assertEqual(r_home.status_code, 200)
        self.assertContains(r_home, 'নির্বাচিত সংগ্রহ')
        self.assertContains(r_home, 'যদ্যপি আমার গুরু')

        # Catalog with Banglish query
        r_cat = self.client.get(reverse('library:catalog'), {'q': 'jodyopi'})
        self.assertEqual(r_cat.status_code, 200)
        self.assertContains(r_cat, 'যদ্যপি আমার গুরু')
        self.assertEqual(r_cat.context['total_books_count'], 1)

        # Catalog empty state
        r_empty = self.client.get(reverse('library:catalog'), {'q': 'no-such-book-xyz'})
        self.assertEqual(r_empty.status_code, 200)
        self.assertContains(r_empty, 'আপনার খোঁজা বইটি তালিকায় পাওয়া যায়নি')

        # Book Detail
        r_detail = self.client.get(reverse('library:book_detail', kwargs={'slug': 'jodyopi-amar-guru'}))
        self.assertEqual(r_detail.status_code, 200)
        self.assertContains(r_detail, 'আহমদ ছফা')
        self.assertContains(r_detail, 'ডেলিভারি চার্জ ৳0')

    def test_live_search_api_and_saved_toggle_api(self):
        # /api/search/
        r_api = self.client.get(reverse('library:api_search'), {'q': '1984'})
        self.assertEqual(r_api.status_code, 200)
        data = r_api.json()
        self.assertGreater(len(data['results']), 0)
        self.assertEqual(data['results'][0]['slug'], 'nineteen-eighty-four-bn')
        self.assertEqual(data['results'][0]['mrp_bn'], '৳440')

        # /api/saved/toggle/ requires auth
        book = Book.objects.get(slug='jodyopi-amar-guru')
        toggle_url = reverse('library:api_toggle_saved', kwargs={'book_id': book.id})
        r_guest = self.client.post(toggle_url)
        self.assertEqual(r_guest.status_code, 401)

        # Authenticated toggle on & off
        user = User.objects.get(email='rafiul@sphotik.com')
        self.client.force_login(user)
        r_save = self.client.post(toggle_url)
        self.assertEqual(r_save.status_code, 200)
        self.assertTrue(r_save.json()['saved'])
        self.assertTrue(SavedBook.objects.filter(user=user, book=book).exists())

        r_unsave = self.client.post(toggle_url)
        self.assertEqual(r_unsave.status_code, 200)
        self.assertFalse(r_unsave.json()['saved'])
        self.assertFalse(SavedBook.objects.filter(user=user, book=book).exists())

    def test_book_request_submission_and_listing(self):
        from apps.library.models import BookRequest

        r_get = self.client.get(reverse('library:request_book'), {'title': 'jodyopi'})
        self.assertEqual(r_get.status_code, 200)
        self.assertContains(r_get, 'jodyopi')

        before = BookRequest.objects.count()
        r_post = self.client.post(reverse('library:request_book'), {
            'title_bn': 'লালসালু',
            'author_bn': 'সৈয়দ ওয়ালীউল্লাহ',
            'publisher_bn': 'নওরোজ কিতাবিস্তান',
            'note_bn': 'খুবই প্রিয় উপন্যাস।',
        })
        self.assertRedirects(r_post, reverse('library:request_book'))
        self.assertEqual(BookRequest.objects.count(), before + 1)

    def test_author_and_publisher_tables_links_and_publisher_discount(self):
        from apps.library.models import Author, Publisher

        # Seeded books automatically linked to Author & Publisher tables
        guru = Book.objects.select_related('author', 'publisher').get(slug='jodyopi-amar-guru')
        self.assertIsNotNone(guru.author)
        self.assertIsNotNone(guru.publisher)
        self.assertEqual(guru.author.name_bn, 'আহমদ ছফা')

        # Book detail page links to Author and Publisher pages
        r_detail = self.client.get(reverse('library:book_detail', kwargs={'slug': guru.slug}))
        self.assertContains(r_detail, reverse('library:author_detail', kwargs={'slug': guru.author.slug}))
        self.assertContains(r_detail, reverse('library:publisher_detail', kwargs={'slug': guru.publisher.slug}))

        # Author page shows all books by that author only
        r_author = self.client.get(reverse('library:author_detail', kwargs={'slug': guru.author.slug}))
        self.assertEqual(r_author.status_code, 200)
        self.assertContains(r_author, guru.author.name_bn)
        self.assertContains(r_author, 'যদ্যপি আমার গুরু')
        self.assertTrue(all(b.author_id == guru.author_id for b in r_author.context['books']))

        # Publisher page shows all books by that publisher only
        r_pub = self.client.get(reverse('library:publisher_detail', kwargs={'slug': guru.publisher.slug}))
        self.assertEqual(r_pub.status_code, 200)
        self.assertContains(r_pub, guru.publisher.name_bn)
        self.assertTrue(all(b.publisher_id == guru.publisher_id for b in r_pub.context['books']))

        # Publisher-wide discount vs per-book custom discount override
        cat = Category.objects.first()
        author = Author.objects.create(name_bn='হুমায়ূন আহমেদ', name_en='Humayun Ahmed')
        pub = Publisher.objects.create(
            name_bn='অন্যপ্রকাশ',
            name_en='Anyaprokash',
            default_discount_percent=25,
        )
        # Book 1: inherits Publisher's 25% discount (sale_discount_percent=None)
        b_inherit = Book.objects.create(
            title_bn='নন্দিত নরকে',
            author=author,
            publisher=pub,
            category=cat,
            mrp=400,
            sale_discount_percent=None,
        )
        self.assertEqual(b_inherit.effective_discount_percent, 25)
        self.assertEqual(b_inherit.sale_price, 300)  # 400 * 0.75

        # Book 2: overrides with book-specific 10% discount
        b_custom = Book.objects.create(
            title_bn='শঙ্খনীল কারাগার',
            author=author,
            publisher=pub,
            category=cat,
            mrp=400,
            sale_discount_percent=10,
        )
        self.assertEqual(b_custom.effective_discount_percent, 10)
        self.assertEqual(b_custom.sale_price, 360)  # 400 * 0.90

        # Updating Publisher discount updates inheriting books automatically, leaves custom override intact
        pub.default_discount_percent = 30
        pub.save()
        b_inherit.refresh_from_db()
        b_custom.refresh_from_db()
        self.assertEqual(b_inherit.effective_discount_percent, 30)
        self.assertEqual(b_inherit.sale_price, 280)
        self.assertEqual(b_custom.effective_discount_percent, 10)
        self.assertEqual(b_custom.sale_price, 360)

        # Book detail page renders effective publisher discount (30% ছাড় & ৳280)
        r_b1 = self.client.get(reverse('library:book_detail', kwargs={'slug': b_inherit.slug}))
        self.assertContains(r_b1, '30% ছাড়')
        self.assertContains(r_b1, '৳280')

    def test_catalog_pagination_16_books_per_page_and_preserves_filters(self):
        # 20 seeded books -> 16 on page 1, 4 on page 2
        r1 = self.client.get(reverse('library:catalog'))
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(len(r1.context['books']), 16)
        self.assertEqual(r1.context['total_books_count'], 20)
        self.assertContains(r1, '?page=2')

        r2 = self.client.get(reverse('library:catalog'), {'page': 2})
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(len(r2.context['books']), 4)
        self.assertEqual(r2.context['page_obj'].start_index(), 17)
        self.assertEqual(r2.context['page_obj'].end_index(), 20)
        self.assertNotContains(r2, 'দেখানো হচ্ছে')

        # Preserves active filters (e.g. available=1 -> 18 books -> 16 + 2)
        r_avail = self.client.get(reverse('library:catalog'), {'available': '1'})
        self.assertEqual(len(r_avail.context['books']), 16)
        self.assertContains(r_avail, 'available=1&amp;page=2')

    def test_optional_publication_year_and_loaned_copies_calculation(self):
        cat = Category.objects.first()
        book = Book.objects.create(
            title_bn='অপ্রকাশিত সাল টেস্ট',
            author_bn='টেস্ট লেখক',
            category=cat,
            mrp=300,
            year=None,
            total_copies=3,
            available_copies=2,
        )
        self.assertIsNone(book.year)
        self.assertEqual(book.loaned_copies, 1)

        resp = self.client.get(reverse('library:book_detail', kwargs={'slug': book.slug}))
        self.assertEqual(resp.status_code, 200)
        self.assertNotContains(resp, '<th>প্রকাশকাল</th>')

    def test_long_book_summary_truncates_with_see_more_modal(self):
        cat = Category.objects.first()
        short_book = Book.objects.create(
            title_bn='ছোট বিবরণ বই',
            author_bn='টেস্ট লেখক',
            category=cat,
            mrp=250,
            summary_bn='একটি সংক্ষিপ্ত ও সুন্দর বিবরণ।',
        )
        r_short = self.client.get(reverse('library:book_detail', kwargs={'slug': short_book.slug}))
        self.assertContains(r_short, 'একটি সংক্ষিপ্ত ও সুন্দর বিবরণ।')
        self.assertNotContains(r_short, 'id="bookSummaryModal"')

        long_text = ' '.join([f'শব্দ{i}' for i in range(1, 65)])
        long_book = Book.objects.create(
            title_bn='বড় বিবরণ বই',
            author_bn='টেস্ট লেখক',
            category=cat,
            mrp=350,
            summary_bn=long_text,
        )
        r_long = self.client.get(reverse('library:book_detail', kwargs={'slug': long_book.slug}))
        self.assertContains(r_long, 'আরও পড়ুন')
        self.assertContains(r_long, 'id="bookSummaryModal"')
        self.assertContains(r_long, 'শব্দ64')

    def test_banglish_search_matches_categories_publishers_and_auto_transliterated_books(self):
        # Banglish category & publisher queries work out of the box
        uponyas_hits = search_books('uponyas')
        self.assertTrue(any(b.category.slug == 'uponyas' for b in uponyas_hits))

        # Newly added Bangla-only book with NO manual title_banglish/author_banglish still matches in Banglish!
        cat = Category.objects.create(name_bn='ভ্রমণকাহিনি')
        book = Book.objects.create(
            title_bn='দেশে বিদেশে',
            author_bn='সৈয়দ মুজতবা আলী',
            publisher_bn='বিশ্বসাহিত্য কেন্দ্র',
            category=cat,
            mrp=350,
        )
        for q in ('deshe bideshe', 'dese bidese', 'mojtoba ali', 'vromonkahini', 'bhromon', 'bishwoshahitto'):
            hits = search_books(q)
            self.assertIn(book.id, [b.id for b in hits], f'Expected Banglish query "{q}" to match new book')

        # Live /api/search/ returns matching authors, publishers, categories AND books together
        r_author = self.client.get(reverse('library:api_search'), {'q': 'mojtoba'}).json()
        self.assertTrue(any(a['name_bn'] == 'সৈয়দ মুজতবা আলী' for a in r_author['authors']))
        self.assertTrue(any(b['title_bn'] == 'দেশে বিদেশে' for b in r_author['results']))

        r_pub = self.client.get(reverse('library:api_search'), {'q': 'bishwoshahitto'}).json()
        self.assertTrue(any(p['name_bn'] == 'বিশ্বসাহিত্য কেন্দ্র' for p in r_pub['publishers']))

        r_cat = self.client.get(reverse('library:api_search'), {'q': 'vromon'}).json()
        self.assertTrue(any(c['name_bn'] == 'ভ্রমণকাহিনি' for c in r_cat['categories']))
