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
        r_all = self.client.get(reverse('donations:leaderboard'))
        self.assertEqual(r_all.status_code, 200)
        self.assertContains(r_all, 'বই প্রদান ও দাতা তালিকা')
        self.assertContains(r_all, 'তানভীর আহমেদ চৌধুরী')

        # District filter
        r_syl = self.client.get(reverse('donations:leaderboard'), {'district': 'সিলেট'})
        self.assertEqual(r_syl.status_code, 200)
        self.assertContains(r_syl, 'ফারজানা আক্তার')
        self.assertNotContains(r_syl, 'তানভীর আহমেদ চৌধুরী')

        # Modal JSON API
        top_donor = Donor.objects.get(display_name_bn='তানভীর আহমেদ চৌধুরী')
        r_api = self.client.get(reverse('donations:api_donor_books', kwargs={'donor_id': top_donor.id}))
        self.assertEqual(r_api.status_code, 200)
        payload = r_api.json()
        self.assertEqual(payload['donor']['name_bn'], 'তানভীর আহমেদ চৌধুরী')
        self.assertEqual(payload['donor']['initial'], 'ত')
        self.assertEqual(payload['donor']['total_books'], 9)
        self.assertEqual(len(payload['books']), 9)
