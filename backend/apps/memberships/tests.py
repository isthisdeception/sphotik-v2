from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.core.templatetags.sphotik_tags import to_bn
from apps.donations.models import Donor
from apps.memberships.models import MembershipApplication
from apps.memberships.services import approve_application, reject_application


class MinimalMembershipTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username='admin_test', email='admin_test@sphotik.com', password='password123',
        )

    def test_guest_can_view_minimal_form_and_submit_book_donation(self):
        resp = self.client.get(reverse('memberships:membership'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'বই ডোনেশনের মাধ্যমে')
        self.assertContains(resp, 'টাকা দিয়ে')
        self.assertContains(resp, 'ইতিমধ্যে বই ডোনেট করেছি')
        self.assertContains(resp, 'বই ডোনেট করতে চাই')

        # Unchecked rules consent is rejected
        r_no_consent = self.client.post(reverse('memberships:membership'), {
            'full_name_bn': 'নাফিসা তাসনিম',
            'phone': '০১৭১৫-০০০১১১',
            'path': 'donate',
            'book_donation_status': 'already_donated',
        })
        self.assertEqual(r_no_consent.status_code, 200)
        self.assertContains(r_no_consent, 'নিয়মাবলিতে সম্মতি')

        post_resp = self.client.post(reverse('memberships:membership'), {
            'full_name_bn': 'নাফিসা তাসনিম',
            'phone': '০১৭১৫-০০০১১১',
            'whatsapp_number': '',  # optional
            'path': 'donate',
            'book_donation_status': 'already_donated',
            'non_refundable_accepted': '1',
        })
        app = MembershipApplication.objects.get(full_name_bn='নাফিসা তাসনিম')
        self.assertEqual(post_resp.status_code, 302)
        self.assertIn(app.application_code, post_resp.url)
        self.assertIsNone(app.user)
        self.assertEqual(app.phone, '01715000111')
        self.assertEqual(app.whatsapp_number, '')
        self.assertEqual(app.book_donation_status, MembershipApplication.BookDonationStatus.ALREADY_DONATED)
        self.assertEqual(app.status, MembershipApplication.Status.PENDING)

        # Following redirect shows minimal confirmation receipt + guest tracking suggestion
        receipt = self.client.get(post_resp.url)
        self.assertEqual(receipt.status_code, 200)
        self.assertContains(receipt, to_bn(app.application_code))
        self.assertContains(receipt, 'ইতিমধ্যে বই ডোনেট করেছি')
        self.assertContains(receipt, '/signup/?next=/profile/')
        self.assertContains(receipt, '/login/?next=/profile/')

        # Admin approval works safely even when applicant has no user account yet
        approve_application(app, reviewer=self.admin)
        app.refresh_from_db()
        self.assertEqual(app.status, MembershipApplication.Status.APPROVED)
        self.assertTrue(Donor.objects.filter(display_name_bn='নাফিসা তাসনিম').exists())

    def test_guest_application_links_to_profile_when_user_logs_in(self):
        existing_user = User.objects.create_user(
            email='existing@sphotik.com',
            password='password123',
            full_name_bn='রাকিবুল ইসলাম',
            email_verified=True,
        )
        post_resp = self.client.post(reverse('memberships:membership'), {
            'full_name_bn': 'রাকিবুল ইসলাম',
            'phone': '01719998877',
            'path': 'donate',
            'book_donation_status': 'already_donated',
            'non_refundable_accepted': '1',
        })
        app = MembershipApplication.objects.get(full_name_bn='রাকিবুল ইসলাম')
        self.assertEqual(post_resp.status_code, 302)
        self.assertIsNone(app.user)

        # User clicks "লগইন করে প্রোফাইল দেখুন" and logs in
        login_resp = self.client.post(reverse('accounts:login'), {
            'email': 'existing@sphotik.com',
            'password': 'password123',
            'next': '/profile/',
        })
        self.assertRedirects(login_resp, '/profile/')

        app.refresh_from_db()
        existing_user.refresh_from_db()
        self.assertEqual(app.user, existing_user)
        self.assertEqual(existing_user.membership_status, User.MembershipStatus.PENDING)

    def test_logged_in_book_donation_want_to_donate_and_approval(self):
        user = User.objects.create_user(
            email='bookdonor@sphotik.com',
            phone='01715000222',
            password='password123',
            full_name_bn='সাদিয়া আফরিন',
            district_bn='ঢাকা',
        )
        self.client.force_login(user)

        # Missing address is rejected when want_to_donate is selected
        r_missing = self.client.post(reverse('memberships:membership'), {
            'full_name_bn': 'সাদিয়া আফরিন',
            'phone': '০১৭১৫-০০০২২২',
            'whatsapp_number': '০১৭১৫-০০০২২২',
            'path': 'donate',
            'book_donation_status': 'want_to_donate',
            'non_refundable_accepted': '1',
        })
        self.assertEqual(r_missing.status_code, 200)
        self.assertContains(r_missing, 'জেলা, থানা এবং বিস্তারিত ঠিকানা')
        self.assertEqual(MembershipApplication.objects.count(), 0)

        # Valid submission with district, thana, and detailed address
        resp = self.client.post(reverse('memberships:membership'), {
            'full_name_bn': 'সাদিয়া আফরিন',
            'phone': '০১৭১৫-০০০২২২',
            'whatsapp_number': '০১৭১৫-০০০২২২',
            'path': 'donate',
            'book_donation_status': 'want_to_donate',
            'district_bn': 'ঢাকা',
            'thana_bn': 'ধানমন্ডি',
            'address_bn': 'রোড ৯/এ, বাড়ি ৪২',
            'non_refundable_accepted': '1',
        })
        self.assertRedirects(resp, reverse('memberships:membership'))

        app = MembershipApplication.objects.get(user=user)
        self.assertEqual(app.whatsapp_number, '01715000222')
        self.assertEqual(app.book_donation_status, MembershipApplication.BookDonationStatus.WANT_TO_DONATE)
        self.assertEqual(app.district_bn, 'ঢাকা')
        self.assertEqual(app.thana_bn, 'ধানমন্ডি')
        self.assertEqual(app.address_bn, 'রোড ৯/এ, বাড়ি ৪২')

        user.refresh_from_db()
        self.assertEqual(user.membership_status, User.MembershipStatus.PENDING)

        # Admin verifies estimated book value and approves
        app.estimated_value_bdt = 2000
        app.save(update_fields=['estimated_value_bdt'])
        approve_application(app, reviewer=self.admin)

        user.refresh_from_db()
        self.assertTrue(user.is_active_member)
        self.assertEqual(user.borrow_limit_bdt, 2000)
        self.assertTrue(Donor.objects.filter(user=user).exists())

    def test_money_path_presets_custom_amount_and_verification(self):
        user = User.objects.create_user(
            email='funder@sphotik.com',
            phone='01711223344',
            password='password123',
            full_name_bn='কামরুল হাসান',
        )
        self.client.force_login(user)

        # Reject below ৳300
        r_low = self.client.post(reverse('memberships:membership'), {
            'full_name_bn': 'কামরুল হাসান',
            'phone': '01711223344',
            'path': 'fund',
            'custom_amount': '200',
            'payment_method': 'bkash',
            'transaction_id': 'TRX01',
            'non_refundable_accepted': '1',
        })
        self.assertContains(r_low, '৳300')
        self.assertEqual(MembershipApplication.objects.count(), 0)

        # Missing Transaction ID rejected
        r_no_trx = self.client.post(reverse('memberships:membership'), {
            'full_name_bn': 'কামরুল হাসান',
            'phone': '01711223344',
            'path': 'fund',
            'fund_amount_bdt': '1500',
            'payment_method': 'nagad',
            'transaction_id': '',
            'non_refundable_accepted': '1',
        })
        self.assertContains(r_no_trx, 'Transaction ID')
        self.assertEqual(MembershipApplication.objects.count(), 0)

        # Valid custom amount submission (Bangla digits)
        r_ok = self.client.post(reverse('memberships:membership'), {
            'full_name_bn': 'কামরুল হাসান',
            'phone': '০১৭১১-২২৩৩৪৪',
            'whatsapp_number': '০১৮১১-৯৯৮৮৭৭',
            'path': 'fund',
            'fund_amount_bdt': '1000',
            'custom_amount': '১৭৫০',
            'payment_method': 'nagad',
            'transaction_id': 'ngd998877',
            'non_refundable_accepted': '1',
        })
        self.assertRedirects(r_ok, reverse('memberships:membership'))
        app = MembershipApplication.objects.get(user=user)
        self.assertEqual(app.fund_amount_bdt, 1750)
        self.assertEqual(app.transaction_id, 'NGD998877')
        self.assertEqual(app.whatsapp_number, '01811998877')

        # Reject resets user status to none
        reject_application(app, reviewer=self.admin)
        user.refresh_from_db()
        self.assertEqual(user.membership_status, User.MembershipStatus.NONE)

        # Approve activates ৳1,750 limit for 3 years
        approve_application(app, reviewer=self.admin)
        user.refresh_from_db()
        self.assertTrue(user.is_active_member)
        self.assertEqual(user.borrow_limit_bdt, 1750)
