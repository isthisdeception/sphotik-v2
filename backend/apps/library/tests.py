from django.core.management import call_command
from django.test import TestCase

from apps.library.models import Book, Category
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
