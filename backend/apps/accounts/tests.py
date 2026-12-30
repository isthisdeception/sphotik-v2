import io
import shutil
import tempfile

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from apps.accounts.models import DeliveryAddress, User, normalize_bd_phone
from apps.core.images import process_avatar_image


def make_test_image(width=800, height=500, fmt='PNG', color=(21, 65, 49)):
    buf = io.BytesIO()
    img = Image.new('RGB', (width, height), color=color)
    img.save(buf, format=fmt)
    buf.seek(0)
    ext = fmt.lower()
    return SimpleUploadedFile(f'test.{ext}', buf.read(), content_type=f'image/{ext}')


class AccountsStep2Tests(TestCase):
    def setUp(self):
        self.temp_media = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.temp_media, ignore_errors=True)

    def test_bd_phone_normalization(self):
        self.assertEqual(normalize_bd_phone('০১৭১২-৪৫৮৯২০'), '01712458920')
        self.assertEqual(normalize_bd_phone('+880 1819-672310'), '01819672310')

    def test_pillow_avatar_crops_to_square_400_webp(self):
        uploaded = make_test_image(width=900, height=450, fmt='PNG')
        processed = process_avatar_image(uploaded)
        self.assertTrue(processed.name.endswith('.webp'))

        out_img = Image.open(io.BytesIO(processed.read()))
        self.assertEqual(out_img.size, (400, 400))
        self.assertEqual(out_img.format, 'WEBP')

    def test_pillow_rejects_oversized_or_corrupt_image(self):
        bad_file = SimpleUploadedFile('fake.jpg', b'not-an-image', content_type='image/jpeg')
        with self.assertRaises(ValidationError):
            process_avatar_image(bad_file)

        huge = SimpleUploadedFile('big.jpg', b'x' * (3 * 1024 * 1024), content_type='image/jpeg')
        with self.assertRaises(ValidationError):
            process_avatar_image(huge, max_mb=2)

    def test_manual_registration_sends_verification_email_and_verifies(self):
        from django.core import mail

        with override_settings(
            MEDIA_ROOT=self.temp_media,
            EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
        ):
            resp = self.client.post(reverse('accounts:signup'), {
                'full_name_bn': 'রাফিউল ইসলাম',
                'email': 'newreader@sphotik.com',
                'password': 'secret123',
                'next': '/',
            })
            self.assertRedirects(resp, reverse('accounts:verify_email_sent'))
            user = User.objects.get(email='newreader@sphotik.com')
            self.assertIsNone(user.phone)
            self.assertFalse(user.email_verified)
            self.assertFalse(bool(user.profile_image))
            self.assertEqual(len(mail.outbox), 1)

            # Login blocked before email verification
            r_unverified = self.client.post(reverse('accounts:login'), {
                'email': 'newreader@sphotik.com',
                'password': 'secret123',
                'next': '/',
            })
            self.assertEqual(r_unverified.status_code, 200)
            self.assertContains(r_unverified, 'ভেরিফাই')

            # Extract verification link from email and click it -> verifies & logs user in
            import re
            match = re.search(r'/verify-email/[^\s]+/', mail.outbox[0].body)
            self.assertIsNotNone(match)
            r_verify = self.client.get(match.group(0))
            self.assertRedirects(r_verify, '/')
            user.refresh_from_db()
            self.assertTrue(user.email_verified)
            self.assertIsNotNone(user.email_verified_at)

    def test_google_oauth_callback_creates_verified_user_and_logs_in(self):
        from unittest.mock import patch

        with override_settings(
            GOOGLE_CLIENT_ID='test-client-id',
            GOOGLE_CLIENT_SECRET='test-client-secret',
        ):
            start_resp = self.client.get(reverse('accounts:google_auth') + '?next=/profile/')
            self.assertEqual(start_resp.status_code, 302)
            self.assertIn('accounts.google.com/o/oauth2/v2/auth', start_resp.url)
            state = self.client.session['google_oauth_state']

            mock_userinfo = {
                'sub': 'google-sub-123456',
                'email': 'google.reader@gmail.com',
                'name': 'সুমাইয়া আক্তার',
                'email_verified': True,
            }
            with patch('apps.accounts.views.exchange_code_for_userinfo', return_value=mock_userinfo):
                cb_resp = self.client.get(
                    reverse('accounts:google_callback') + f'?state={state}&code=mock-auth-code'
                )
            self.assertRedirects(cb_resp, '/profile/')
            user = User.objects.get(email='google.reader@gmail.com')
            self.assertTrue(user.email_verified)
            self.assertEqual(user.google_sub, 'google-sub-123456')
            self.assertEqual(user.auth_provider, User.AuthProvider.GOOGLE)

    def test_login_by_email_only_rejects_phone(self):
        User.objects.create_user(
            email='reader@sphotik.com',
            phone='01819672310',
            password='password123',
            full_name_bn='তাসনিম জাহান',
            email_verified=True,
        )
        # Login by email succeeds
        r1 = self.client.post(reverse('accounts:login'), {
            'email': 'READER@sphotik.com',
            'password': 'password123',
            'next': '/',
        })
        self.assertRedirects(r1, '/')
        self.client.post(reverse('accounts:logout'))

        # Login by phone number is rejected (email only)
        r2 = self.client.post(reverse('accounts:login'), {
            'email': '01819672310',
            'password': 'password123',
            'next': '/',
        })
        self.assertEqual(r2.status_code, 200)
        self.assertContains(r2, 'সঠিক ইমেইল')

    def test_open_redirect_protection_on_next(self):
        User.objects.create_user(email='safe@sphotik.com', password='password123', email_verified=True)
        resp = self.client.post(reverse('accounts:login'), {
            'email': 'safe@sphotik.com',
            'password': 'password123',
            'next': 'https://evil.example.com/phish',
        })
        self.assertRedirects(resp, '/')

    def test_delivery_address_max_three_and_default_switch(self):
        user = User.objects.create_user(email='addr@sphotik.com', password='password123')
        a1 = DeliveryAddress.objects.create(
            user=user, label_bn='বাসা', district_bn='ঢাকা', area_bn='ধানমন্ডি',
            address_line_bn='রোড ৯/এ', phone='01711111111',
        )
        self.assertTrue(a1.is_default)
        DeliveryAddress.objects.create(
            user=user, label_bn='অফিস', district_bn='ঢাকা', area_bn='তেজগাঁও',
            address_line_bn='কারওয়ান বাজার', phone='01711111112', is_default=True,
        )
        a1.refresh_from_db()
        self.assertFalse(a1.is_default)

        DeliveryAddress.objects.create(
            user=user, label_bn='তৃতীয়', district_bn='চট্টগ্রাম', area_bn='নাসিরাবাদ',
            address_line_bn='রোড ৪', phone='01711111113',
        )
        with self.assertRaises(ValidationError):
            DeliveryAddress.objects.create(
                user=user, label_bn='চতুর্থ', district_bn='সিলেট', area_bn='জিন্দাবাজার',
                address_line_bn='রোড ১', phone='01711111114',
            )

    def test_profile_avatar_upload_remove_and_donor_sync(self):
        from datetime import date
        from apps.donations.models import Donor

        with override_settings(MEDIA_ROOT=self.temp_media):
            user = User.objects.create_user(
                email='prof@sphotik.com',
                phone='01799000111',
                password='password123',
                full_name_bn='আরিফা ইসলাম',
                district_bn='ঢাকা',
            )
            donor = Donor.objects.create(
                user=user,
                display_name_bn='আরিফা ইসলাম',
                district_bn='ঢাকা',
                joined_date=date(2025, 1, 1),
            )

            # Guest redirected to login
            r_guest = self.client.get(reverse('accounts:profile'))
            self.assertEqual(r_guest.status_code, 302)
            self.assertIn('/login/', r_guest.url)

            self.client.force_login(user)
            r_prof = self.client.get(reverse('accounts:profile'))
            self.assertEqual(r_prof.status_code, 200)
            self.assertContains(r_prof, 'আরিফা ইসলাম')

            # Upload profile photo -> processed to WebP & visible on linked Donor!
            r_up = self.client.post(reverse('accounts:profile_avatar'), {
                'action': 'upload',
                'profile_image': make_test_image(width=500, height=700, fmt='PNG'),
            })
            self.assertRedirects(r_up, reverse('accounts:profile'))
            user.refresh_from_db()
            donor.refresh_from_db()
            self.assertTrue(user.profile_image.name.endswith('.webp'))
            self.assertEqual(donor.resolved_avatar_url, user.profile_image.url)

            # Remove profile photo -> resets back to monogram
            r_rm = self.client.post(reverse('accounts:profile_avatar'), {'action': 'remove'})
            self.assertRedirects(r_rm, reverse('accounts:profile'))
            user.refresh_from_db()
            donor.refresh_from_db()
            self.assertFalse(bool(user.profile_image))
            self.assertEqual(donor.resolved_avatar_url, '')

    def test_active_members_admin_and_custom_per_member_limits(self):
        from datetime import timedelta
        from django.utils import timezone

        admin_user = User.objects.create_superuser(
            username='admin_lim', email='admin_lim@sphotik.com', password='password123',
        )
        active = User.objects.create_user(
            email='customlim@sphotik.com',
            phone='01722334455',
            password='password123',
            full_name_bn='মাহমুদ হাসান',
            membership_status=User.MembershipStatus.ACTIVE,
            borrow_limit_bdt=4500,
            max_borrow_books_limit=8,
            membership_started_at=timezone.now(),
            membership_expires_at=timezone.now() + timedelta(days=365),
        )
        pending = User.objects.create_user(
            email='pendlim@sphotik.com',
            phone='01722334466',
            password='password123',
            full_name_bn='অপেক্ষমাণ পাঠক',
            membership_status=User.MembershipStatus.PENDING,
        )

        # Custom per-member limits are respected directly without artificial 3000/5 caps
        self.assertEqual(active.effective_borrow_limit, 4500)
        self.assertEqual(active.max_borrow_books, 8)
        self.assertEqual(pending.effective_borrow_limit, 0)
        self.assertEqual(pending.max_borrow_books, 0)

        # Active Members admin list displays only active members
        self.client.force_login(admin_user)
        url = reverse('admin:accounts_activemember_changelist')
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'মাহমুদ হাসান')
        self.assertNotContains(resp, 'অপেক্ষমাণ পাঠক')

        # Member detail edit page also renders cleanly with English (Bangla) dropdown choices
        change_url = reverse('admin:accounts_activemember_change', args=[active.pk])
        change_resp = self.client.get(change_url)
        self.assertEqual(change_resp.status_code, 200)
        self.assertContains(change_resp, 'Active Member (সক্রিয় সদস্য)')

    def test_forgot_password_email_reset_and_single_use_token(self):
        import re
        from django.core import mail

        user = User.objects.create_user(
            email='forgot@sphotik.com',
            password='oldpassword123',
            full_name_bn='রাকিবুল ইসলাম',
            email_verified=True,
        )

        with override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend'):
            req_resp = self.client.post(reverse('accounts:password_reset'), {
                'email': 'forgot@sphotik.com',
            })
            self.assertRedirects(req_resp, reverse('accounts:password_reset_done'))
            self.assertEqual(len(mail.outbox), 1)

            match = re.search(r'/reset-password/[^\s]+/', mail.outbox[0].body)
            self.assertIsNotNone(match)
            reset_path = match.group(0)

            # Confirm page loads
            self.assertEqual(self.client.get(reset_path).status_code, 200)

            # Submit new password
            set_resp = self.client.post(reset_path, {
                'new_password1': 'newpass456',
                'new_password2': 'newpass456',
            })
            self.assertRedirects(set_resp, reverse('accounts:login'))

            # Old token is now invalidated (single-use)
            reused = self.client.get(reset_path)
            self.assertContains(reused, 'সঠিক নয়')

            # Login succeeds with the new password
            login_resp = self.client.post(reverse('accounts:login'), {
                'email': 'forgot@sphotik.com',
                'password': 'newpass456',
                'next': '/',
            })
            self.assertRedirects(login_resp, '/')

    def test_profile_avatar_10mb_limit_ajax_upload_and_profile_update_modal(self):
        with override_settings(MEDIA_ROOT=self.temp_media):
            user = User.objects.create_user(
                email='cropper@sphotik.com',
                phone='01755667788',
                password='password123',
                full_name_bn='তানভীর আহমেদ',
                district_bn='ঢাকা',
                email_verified=True,
            )
            self.client.force_login(user)

            # Profile page includes crop modal & visible Profile Update button/modal
            prof_resp = self.client.get(reverse('accounts:profile'))
            self.assertEqual(prof_resp.status_code, 200)
            self.assertContains(prof_resp, 'id="avatarCropModal"')
            self.assertContains(prof_resp, 'id="profileUpdateModal"')
            self.assertContains(prof_resp, 'প্রোফাইল আপডেট করুন')

            # Files over 10 MB are rejected with 400 JSON on AJAX upload
            oversized = SimpleUploadedFile(
                'too_big.jpg',
                b'x' * (10 * 1024 * 1024 + 1024),
                content_type='image/jpeg',
            )
            r_big = self.client.post(
                reverse('accounts:profile_avatar'),
                {'action': 'upload', 'profile_image': oversized},
                HTTP_X_REQUESTED_WITH='XMLHttpRequest',
            )
            self.assertEqual(r_big.status_code, 400)
            big_json = r_big.json()
            self.assertFalse(big_json['ok'])
            self.assertIn('10 MB', big_json['message_bn'])

            # Valid image via AJAX is compressed to WebP and saved to DB
            r_ok = self.client.post(
                reverse('accounts:profile_avatar'),
                {'action': 'upload', 'profile_image': make_test_image(width=1200, height=900, fmt='PNG')},
                HTTP_X_REQUESTED_WITH='XMLHttpRequest',
            )
            self.assertEqual(r_ok.status_code, 200)
            ok_json = r_ok.json()
            self.assertTrue(ok_json['ok'])
            self.assertGreaterEqual(ok_json['size_kb'], 1)
            user.refresh_from_db()
            self.assertTrue(user.profile_image.name.endswith('.webp'))

            # Profile update modal submission updates info and redirects to /profile/
            r_upd = self.client.post(reverse('accounts:profile_update'), {
                'full_name_bn': 'তানভীর হাসান',
                'phone': '01811223344',
                'district_bn': 'চট্টগ্রাম',
                'next': reverse('accounts:profile'),
            })
            self.assertRedirects(r_upd, reverse('accounts:profile'))
            user.refresh_from_db()
            self.assertEqual(user.full_name_bn, 'তানভীর হাসান')
            self.assertEqual(user.phone, '01811223344')
            self.assertEqual(user.district_bn, 'চট্টগ্রাম')
