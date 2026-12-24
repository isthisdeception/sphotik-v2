from django.test import TestCase
from django.urls import reverse

from apps.core.templatetags.sphotik_tags import first_initial, format_bdt, to_bn


class SphotikCoreStep1Tests(TestCase):
    def test_to_bn_filter(self):
        self.assertEqual(to_bn(1234), '১২৩৪')
        self.assertEqual(to_bn('2026-12-24'), '২০২৬-১২-২৪')
        self.assertEqual(to_bn(None), '')

    def test_format_bdt_filter(self):
        self.assertEqual(format_bdt(1), '৳১')
        self.assertEqual(format_bdt(300), '৳৩০০')
        self.assertEqual(format_bdt(1500), '৳১,৫০০')
        self.assertEqual(format_bdt(3000), '৳৩,০০০')
        self.assertEqual(format_bdt(125000), '৳১,২৫,০০০')

    def test_first_initial_filter(self):
        self.assertEqual(first_initial('রাফিউল ইসলাম'), 'র')
        self.assertEqual(first_initial('  তাসনিম জাহান'), 'ত')
        self.assertEqual(first_initial(''), 'স')

    def test_home_page_renders(self):
        response = self.client.get(reverse('library:home'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'SPHOTIK')
        self.assertContains(response, 'সদস্যভিত্তিক লাইব্রেরি · বাংলাদেশ')
        self.assertContains(response, 'বই ধার নিন। পড়ুন। ফেরত দিন।')
        self.assertNotContains(response, 'বাং / EN')

    def test_unified_rules_page_renders_all_7_chapters(self):
        response = self.client.get(reverse('rules'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-bs-spy="scroll"')
        for i in range(1, 8):
            self.assertContains(response, f'id="chapter-{i}"')
        self.assertContains(response, 'অফেরতযোগ্য')
        self.assertContains(response, '৳১')

    def test_payment_methods_api_and_membership_reflect_backend_db(self):
        from apps.core.models import PaymentMethod

        PaymentMethod.objects.create(
            slug='upay',
            name_bn='উপায়',
            type_bn='পার্সোনাল (সেন্ড মানি)',
            account_number='01611-998877',
            is_active=True,
            display_order=10,
        )
        PaymentMethod.objects.create(
            slug='hidden_pay',
            name_bn='লুকানো মাধ্যম',
            account_number='01500-000000',
            is_active=False,
            display_order=11,
        )

        api_resp = self.client.get(reverse('api_payment_methods'))
        self.assertEqual(api_resp.status_code, 200)
        self.assertEqual(api_resp['Access-Control-Allow-Origin'], '*')
        slugs = [m['id'] for m in api_resp.json()['payment_methods']]
        self.assertIn('upay', slugs)
        self.assertNotIn('hidden_pay', slugs)

        mem_resp = self.client.get(reverse('memberships:membership'))
        self.assertEqual(mem_resp.status_code, 200)
        self.assertContains(mem_resp, 'উপায়')
        self.assertContains(mem_resp, '০১৬১১-৯৯৮৮৭৭')
        self.assertNotContains(mem_resp, 'লুকানো মাধ্যম')

    def test_auto_slug_generation_for_category_book_and_payment_method(self):
        from apps.core.models import PaymentMethod
        from apps.library.models import Book, Category

        c1 = Category.objects.create(name_bn='ভ্রমণকাহিনি', name_en='Travelogue')
        self.assertEqual(c1.slug, 'travelogue')

        c2 = Category.objects.create(name_bn='ভ্রমণকাহিনি', name_en='Travelogue')
        self.assertEqual(c2.slug, 'travelogue-2')

        c3 = Category.objects.create(name_bn='রহস্য উপন্যাস')
        self.assertTrue(bool(c3.slug))

        b1 = Book.objects.create(
            title_bn='পথের পাঁচালী',
            author_bn='বিভূতিভূষণ বন্দ্যোপাধ্যায়',
            category=c1,
            mrp=350,
        )
        self.assertTrue(bool(b1.slug))

        b2 = Book.objects.create(
            title_bn='পথের পাঁচালী',
            author_bn='বিভূতিভূষণ বন্দ্যোপাধ্যায়',
            category=c1,
            mrp=400,
        )
        self.assertEqual(b2.slug, f'{b1.slug}-2')

        pm = PaymentMethod.objects.create(name_bn='সেলফিন', account_number='01700-111222')
        self.assertTrue(bool(pm.slug))
