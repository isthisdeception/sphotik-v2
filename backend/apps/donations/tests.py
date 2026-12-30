import io
import shutil
import tempfile
from datetime import date

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from apps.accounts.models import User
from apps.donations.models import DonatedBook, Donor


def _make_avatar(color=(21, 65, 49)):
    buf = io.BytesIO()
    Image.new('RGB', (300, 300), color=color).save(buf, format='PNG')
    buf.seek(0)
    return SimpleUploadedFile('avatar.png', buf.read(), content_type='image/png')


class DonationsStep5Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_sphotik', verbosity=0)

    def setUp(self):
        self.temp_media = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.temp_media, ignore_errors=True)

    def test_seed_populates_12_donors_idempotently(self):
        self.assertEqual(Donor.objects.count(), 12)
        initial_books = DonatedBook.objects.count()
        self.assertGreaterEqual(initial_books, 60)

        # Idempotency check
        call_command('seed_sphotik', verbosity=0)
        self.assertEqual(Donor.objects.count(), 12)
        self.assertEqual(DonatedBook.objects.count(), initial_books)

    def test_donor_avatar_resolution_priority(self):
        with override_settings(MEDIA_ROOT=self.temp_media):
            user = User.objects.create_user(
                email='donoruser@sphotik.com',
                password='password123',
                full_name_bn='আরিফ হাসান',
            )
            donor = Donor.objects.create(
                user=user,
                display_name_bn='আরিফ হাসান',
                district_bn='ঢাকা',
                joined_date=date(2025, 1, 10),
            )
            # 1. Neither has image -> empty string (monogram fallback)
            self.assertEqual(donor.resolved_avatar_url, '')

            # 2. User has profile_image -> donor inherits user's avatar
            user.profile_image.save('user_av.png', _make_avatar((21, 65, 49)), save=True)
            donor.refresh_from_db()
            self.assertEqual(donor.resolved_avatar_url, user.profile_image.url)

            # 3. Direct donor.profile_image overrides linked user's photo
            donor.profile_image.save('donor_av.png', _make_avatar((122, 59, 46)), save=True)
            donor.refresh_from_db()
            self.assertEqual(donor.resolved_avatar_url, donor.profile_image.url)

    def test_leaderboard_filters_and_donor_books_api(self):
        from apps.donations.models import DonorPhoto

        with override_settings(MEDIA_ROOT=self.temp_media):
            r_all = self.client.get(reverse('donations:leaderboard'))
            self.assertEqual(r_all.status_code, 200)
            self.assertContains(r_all, 'বই ডোনেশন তালিকা')
            self.assertContains(r_all, 'তানভীর আহমেদ চৌধুরী')

            # Custom standalone donor with private phone, private note, public description & multiple photos
            custom = Donor.objects.create(
                display_name_bn='সাইফুল ইসলাম',
                district_bn='ধানমন্ডি, ঢাকা',
                phone='01799-887766',
                books_donated_count=14,
                joined_date=date(2026, 12, 20),
                public_description_bn='সবগুলো বই নতুনের মতো অবস্থায় আছে।',
                private_admin_note='ভেরিফাইড — প্রাইভেট অ্যাডমিন নোট',
                is_public=True,
            )
            p1 = DonorPhoto(donor=custom, caption_bn='ছবি 1', display_order=1)
            p1.image.save('p1.png', _make_avatar((21, 65, 49)), save=True)
            p2 = DonorPhoto(donor=custom, caption_bn='ছবি 2', display_order=2)
            p2.image.save('p2.png', _make_avatar((122, 59, 46)), save=True)

            # Public leaderboard must NOT leak private phone or private admin note
            r_board = self.client.get(reverse('donations:leaderboard'))
            self.assertContains(r_board, 'সাইফুল ইসলাম')
            self.assertContains(r_board, '14 টি বই')
            self.assertNotContains(r_board, '01799-887766')
            self.assertNotContains(r_board, 'প্রাইভেট অ্যাডমিন নোট')

            # Modal JSON API returns public info + unlimited photos, NEVER private phone/note
            r_api = self.client.get(reverse('donations:api_donor_books', kwargs={'donor_id': custom.id}))
            self.assertEqual(r_api.status_code, 200)
            payload = r_api.json()
            self.assertEqual(payload['donor']['name_bn'], 'সাইফুল ইসলাম')
            self.assertEqual(payload['donor']['total_books'], 14)
            self.assertEqual(payload['donor']['public_description_bn'], 'সবগুলো বই নতুনের মতো অবস্থায় আছে।')
            self.assertNotIn('phone', payload['donor'])
            self.assertNotIn('private_admin_note', payload['donor'])
            self.assertNotIn('01799-887766', r_api.content.decode('utf-8'))
            self.assertNotIn('প্রাইভেট অ্যাডমিন নোট', r_api.content.decode('utf-8'))
            self.assertEqual(len(payload['photos']), 2)

    def test_donate_page_shows_two_stats_and_direct_form_saves_to_membership_application(self):
        from apps.memberships.models import MembershipApplication

        r_board = self.client.get(reverse('donations:leaderboard'))
        self.assertEqual(r_board.status_code, 200)
        self.assertNotContains(r_board, 'মোট দাতা')
        self.assertNotContains(r_board, 'মোট প্রাপ্ত বই')
        self.assertNotContains(r_board, 'অংশগ্রহণকারী জেলা')
        self.assertContains(r_board, 'donor-row-top-1')
        self.assertContains(r_board, 'শীর্ষ দাতা')
        self.assertNotContains(r_board, 'donor-row-top-2')
        self.assertNotContains(r_board, '2য় শীর্ষ')
        self.assertContains(r_board, reverse('donations:donate_apply'))

        # Pagination: 12 seeded donors -> 10 on page 1, 2 on page 2 (ranks 11-12, no top-1 highlight on page 2)
        self.assertEqual(len(r_board.context['donors']), 10)
        self.assertEqual(r_board.context['donors'][0].rank, 1)
        self.assertEqual(r_board.context['donors'][-1].rank, 10)
        self.assertContains(r_board, '?page=2')

        r_page2 = self.client.get(reverse('donations:leaderboard') + '?page=2')
        self.assertEqual(r_page2.status_code, 200)
        self.assertEqual(len(r_page2.context['donors']), 2)
        self.assertEqual(r_page2.context['donors'][0].rank, 11)
        self.assertNotContains(r_page2, 'donor-row-top-1')
        self.assertNotContains(r_page2, 'শীর্ষ দাতা')

        r_form = self.client.get(reverse('donations:donate_apply'))
        self.assertEqual(r_form.status_code, 200)

        r_post = self.client.post(reverse('donations:donate_apply'), {
            'full_name_bn': 'নাফিজ আহমেদ',
            'phone': '01755-123456',
            'whatsapp_number': '01755-123456',
            'district_bn': 'ঢাকা',
            'thana_bn': 'উত্তরা',
            'address_bn': 'সেক্টর 7, রোড 12, বাসা 8',
        })
        app = MembershipApplication.objects.get(full_name_bn='নাফিজ আহমেদ')
        self.assertEqual(r_post.status_code, 302)
        self.assertIn(app.application_code, r_post.url)
        self.assertEqual(app.path, MembershipApplication.Path.DONATE)
        self.assertEqual(app.book_donation_status, MembershipApplication.BookDonationStatus.WANT_TO_DONATE)
        self.assertEqual(app.phone, '01755123456')
        self.assertEqual(app.whatsapp_number, '01755123456')
        self.assertEqual(app.district_bn, 'ঢাকা')
        self.assertEqual(app.thana_bn, 'উত্তরা')
        self.assertEqual(app.address_bn, 'সেক্টর 7, রোড 12, বাসা 8')

        r_receipt = self.client.get(r_post.url)
        self.assertEqual(r_receipt.status_code, 200)
        self.assertContains(r_receipt, app.application_code)

    def test_tied_donors_rank_earlier_donation_date_first(self):
        later = Donor.objects.create(
            display_name_bn='পরের দাতা',
            district_bn='ঢাকা',
            books_donated_count=50,
            joined_date=date(2026, 6, 8),
            is_public=True,
        )
        earlier = Donor.objects.create(
            display_name_bn='আগের দাতা',
            district_bn='চট্টগ্রাম',
            books_donated_count=50,
            joined_date=date(2026, 5, 22),
            is_public=True,
        )

        resp = self.client.get(reverse('donations:leaderboard'))
        self.assertEqual(resp.status_code, 200)
        donors = resp.context['donors']
        self.assertEqual(donors[0].id, earlier.id)
        self.assertEqual(donors[1].id, later.id)
