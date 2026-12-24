import io
import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from apps.accounts.models import User
from apps.donations.models import DonatedBook, Donor
from apps.memberships.models import ApplicationBookItem, MembershipApplication
from apps.memberships.services import approve_application, reject_application


def _make_photo(w=600, h=800, color=(21, 65, 49)):
    buf = io.BytesIO()
    Image.new('RGB', (w, h), color=color).save(buf, format='JPEG')
    buf.seek(0)
    return SimpleUploadedFile('book.jpg', buf.read(), content_type='image/jpeg')


class MembershipsStep6Tests(TestCase):
    def setUp(self):
        self.temp_media = tempfile.mkdtemp()
        self.admin = User.objects.create_superuser(
            username='admin_test', email='admin_test@sphotik.com', password='password123',
        )

    def tearDown(self):
        shutil.rmtree(self.temp_media, ignore_errors=True)

    def test_guest_sees_mandatory_login_gate(self):
        resp = self.client.get(reverse('memberships:membership'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'সদস্যপদের আবেদন করতে হলে আগে লগইন করতে হবে।')

        post_resp = self.client.post(reverse('memberships:membership'), {'path': 'fund'})
        self.assertEqual(post_resp.status_code, 302)
        self.assertIn('/login/', post_resp.url)

    def test_donate_application_and_admin_approval_syncs_donor_with_member_avatar(self):
        with override_settings(MEDIA_ROOT=self.temp_media):
            user = User.objects.create_user(
                email='bookdonor@sphotik.com',
                phone='01715000111',
                password='password123',
                full_name_bn='সাদিয়া আফরিন',
                district_bn='ঢাকা',
            )
            user.profile_image.save('sadia.jpg', _make_photo(400, 400), save=True)
            self.client.force_login(user)

            resp = self.client.post(reverse('memberships:membership'), {
                'path': 'donate',
                'full_name_bn': 'সাদিয়া আফরিন',
                'phone': '০১৭১৫-০০০১১১',
                'district_bn': 'ঢাকা',
                'address_bn': 'রোড ৩, ধানমন্ডি',
                'handover_method': 'dhaka_pickup',
                'non_refundable_accepted': 'on',
                'book_row_index[]': ['0', '1'],
                'book_title[]': ['চিলেকোঠার সেপাই', 'যদ্যপি আমার গুরু'],
                'book_author[]': ['আখতারুজ্জামান ইলিয়াস', 'আহমদ ছফা'],
                'book_mrp[]': ['২৫০০', '১০০০'],
                'book_condition[]': ['নতুনের মতো', 'ভালো'],
                'book_photo_0': _make_photo(),
            })
            self.assertRedirects(resp, reverse('memberships:membership'))

            app = MembershipApplication.objects.get(user=user)
            self.assertEqual(app.status, MembershipApplication.Status.PENDING)
            self.assertEqual(app.estimated_value_bdt, 3500)
            self.assertEqual(app.book_items.count(), 2)
            self.assertTrue(bool(app.book_items.first().photo))

            user.refresh_from_db()
            self.assertEqual(user.membership_status, User.MembershipStatus.PENDING)

            # Approve -> activates 3-year membership (capped at 3000) & syncs Donor with user's avatar!
            approve_application(app, reviewer=self.admin)
            user.refresh_from_db()
            self.assertTrue(user.is_active_member)
            self.assertEqual(user.borrow_limit_bdt, 3000)
            self.assertIsNotNone(user.membership_expires_at)

            donor = Donor.objects.get(user=user)
            self.assertEqual(donor.display_name_bn, 'সাদিয়া আফরিন')
            self.assertEqual(donor.resolved_avatar_url, user.profile_image.url)
            self.assertEqual(DonatedBook.objects.filter(donor=donor).count(), 2)

    def test_fund_application_validation_approval_and_rejection(self):
        user = User.objects.create_user(
            email='funder@sphotik.com', password='password123', full_name_bn='কামরুল হাসান',
        )
        self.client.force_login(user)

        # Reject below ৳300
        r_low = self.client.post(reverse('memberships:membership'), {
            'path': 'fund',
            'fund_amount_bdt': '200',
            'payment_method': 'bkash',
            'sender_phone': '01711111111',
            'transaction_id': 'TRX01',
            'non_refundable_accepted': 'on',
        })
        self.assertContains(r_low, '৳৩০০ থেকে ৳৩,০০০')
        self.assertEqual(MembershipApplication.objects.count(), 0)

        # Valid ৳1500 submission
        r_ok = self.client.post(reverse('memberships:membership'), {
            'path': 'fund',
            'fund_amount_bdt': '১৫০০',
            'payment_method': 'nagad',
            'sender_phone': '০১৭১১-২২৩৩৪৪',
            'transaction_id': 'NGD998877',
            'non_refundable_accepted': 'on',
        })
        self.assertRedirects(r_ok, reverse('memberships:membership'))
        app = MembershipApplication.objects.get(user=user)
        self.assertEqual(app.fund_amount_bdt, 1500)

        # Reject resets status to none
        reject_application(app, reviewer=self.admin)
        user.refresh_from_db()
        self.assertEqual(user.membership_status, User.MembershipStatus.NONE)

        # Approve activates 1500 limit for 3 years
        approve_application(app, reviewer=self.admin)
        user.refresh_from_db()
        self.assertTrue(user.is_active_member)
        self.assertEqual(user.borrow_limit_bdt, 1500)
