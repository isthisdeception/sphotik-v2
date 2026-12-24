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
