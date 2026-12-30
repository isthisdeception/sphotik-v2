from django.test import TestCase
from django.urls import reverse

from apps.core.templatetags.sphotik_tags import first_initial, format_bdt, to_bn


class SphotikCoreStep1Tests(TestCase):
    def test_to_bn_filter(self):
        self.assertEqual(to_bn(1234), '1234')
        self.assertEqual(to_bn('২০২৬-১২-২৪'), '2026-12-24')
        self.assertEqual(to_bn(None), '')

    def test_format_bdt_filter(self):
        self.assertEqual(format_bdt(1), '৳1')
        self.assertEqual(format_bdt(300), '৳300')
        self.assertEqual(format_bdt(1500), '৳1,500')
        self.assertEqual(format_bdt(3000), '৳3,000')
        self.assertEqual(format_bdt(125000), '৳1,25,000')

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
        self.assertNotContains(response, 'সেবা ফি')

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
        self.assertContains(mem_resp, '01611-998877')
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

    def test_editable_courier_fees_reflect_in_api_and_rules(self):
        from apps.core.models import DeliveryFeeConfig, get_effective_rules

        cfg = DeliveryFeeConfig.objects.create(
            dhaka_inside_send_fee_bdt=70,
            dhaka_inside_return_fee_bdt=60,
            dhaka_outside_send_fee_bdt=130,
            dhaka_outside_return_fee_bdt=120,
            service_fee_bdt=5,
        )
        self.assertEqual(cfg.courier_dhaka_inside_bdt, 130)
        self.assertEqual(cfg.courier_dhaka_outside_bdt, 250)

        rules = get_effective_rules()
        self.assertEqual(rules['COURIER_DHAKA_INSIDE_SEND_BDT'], 70)
        self.assertEqual(rules['COURIER_DHAKA_INSIDE_RETURN_BDT'], 60)
        self.assertEqual(rules['COURIER_DHAKA_INSIDE_BDT'], 130)
        self.assertEqual(rules['COURIER_DHAKA_OUTSIDE_SEND_BDT'], 130)
        self.assertEqual(rules['COURIER_DHAKA_OUTSIDE_RETURN_BDT'], 120)
        self.assertEqual(rules['COURIER_DHAKA_OUTSIDE_BDT'], 250)
        self.assertEqual(rules['SERVICE_FEE_BDT'], 5)

        resp = self.client.get(reverse('api_courier_fees'))
        self.assertEqual(resp.status_code, 200)
        data = resp.json()['courier_fees']
        self.assertEqual(data['dhaka_inside_send_fee_bdt'], 70)
        self.assertEqual(data['dhaka_inside_return_fee_bdt'], 60)
        self.assertEqual(data['courier_dhaka_inside_bdt'], 130)
        self.assertEqual(data['dhaka_outside_send_fee_bdt'], 130)
        self.assertEqual(data['dhaka_outside_return_fee_bdt'], 120)
        self.assertEqual(data['courier_dhaka_outside_bdt'], 250)
        self.assertEqual(data['service_fee_bdt'], 5)

    def test_heic_upload_optimizes_to_webp_and_enforces_30mb_limit(self):
        import io
        from django.core.exceptions import ValidationError
        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image
        import pillow_heif

        from apps.core.images import process_book_photo

        # Create a genuine in-memory .heic image (large 2400x1800)
        pillow_heif.register_heif_opener()
        src_img = Image.new('RGB', (2400, 1800), color=(21, 65, 49))
        heif_buf = io.BytesIO()
        heif_file = pillow_heif.from_pillow(src_img)
        heif_file.save(heif_buf)
        heif_buf.seek(0)
        uploaded_heic = SimpleUploadedFile('iphone_photo.heic', heif_buf.read(), content_type='image/heic')

        # Should convert cleanly to lightweight resized WebP
        optimized = process_book_photo(uploaded_heic)
        self.assertTrue(optimized.name.endswith('.webp'))
        out_img = Image.open(io.BytesIO(optimized.read()))
        self.assertEqual(out_img.format, 'WEBP')
        self.assertLessEqual(out_img.width, 1000)
        self.assertLessEqual(out_img.height, 1400)

        # File over 30 MB raises clear 30 MB warning
        class _FakeOversizedFile:
            size = 31 * 1024 * 1024
            name = 'huge.heic'

        with self.assertRaises(ValidationError) as ctx:
            process_book_photo(_FakeOversizedFile())
        self.assertIn('30 MB', ctx.exception.messages[0])

    def test_one_click_book_purchase_toggle_controls_entire_site_and_api(self):
        from apps.accounts.models import User
        from apps.core.models import get_delivery_fee_config
        from apps.library.models import Book, Category

        admin_user = User.objects.create_superuser(
            username='toggle_admin',
            email='toggle_admin@sphotik.com',
            password='password123',
        )
        member = User.objects.create_user(
            email='toggle_member@sphotik.com',
            password='password123',
            full_name_bn='সদস্য টেস্ট',
            membership_status=User.MembershipStatus.ACTIVE,
            borrow_limit_bdt=2000,
        )
        cat = Category.objects.create(name_bn='উপন্যাস', name_en='Novel')
        book = Book.objects.create(
            title_bn='পদ্মা নদীর মাঝি',
            author_bn='মানিক বন্দ্যোপাধ্যায়',
            category=cat,
            mrp=400,
            can_buy_new=True,
            sale_discount_percent=20,
            available_copies=2,
            total_copies=2,
        )

        cfg = get_delivery_fee_config()
        self.assertTrue(cfg.book_purchase_enabled)

        # ON by default: book detail, catalog, rules, and API show purchase option
        self.assertContains(self.client.get(reverse('library:book_detail', kwargs={'slug': book.slug})), 'নতুন কপি কিনুন')
        self.assertContains(self.client.get(reverse('library:catalog')), 'ক্রয় সুবিধা')
        self.assertContains(self.client.get(reverse('rules')), 'id="chapter-5"')
        self.assertTrue(self.client.get(reverse('api_courier_fees')).json()['courier_fees']['book_purchase_enabled'])

        # 1-click Admin POST turns Book Purchase OFF
        self.client.force_login(admin_user)
        changelist_url = reverse('admin:core_deliveryfeeconfig_changelist')
        toggle_resp = self.client.post(changelist_url, {'_toggle_book_purchase': str(cfg.pk)})
        self.assertEqual(toggle_resp.status_code, 302)

        cfg.refresh_from_db()
        self.assertFalse(cfg.book_purchase_enabled)

        # OFF: UI hides buy module everywhere and API blocks adding buy items
        self.assertNotContains(self.client.get(reverse('library:book_detail', kwargs={'slug': book.slug})), 'নতুন কপি কিনুন')
        self.assertNotContains(self.client.get(reverse('library:catalog')), 'ক্রয় সুবিধা')
        self.assertNotContains(self.client.get(reverse('rules')), 'id="chapter-5"')
        self.assertFalse(self.client.get(reverse('api_courier_fees')).json()['courier_fees']['book_purchase_enabled'])

        self.client.force_login(member)
        add_resp = self.client.post(
            reverse('circulation:api_cart_buy_add'),
            {'book_id': book.id, 'quantity': 1},
        )
        self.assertEqual(add_resp.status_code, 400)
        self.assertEqual(add_resp.json()['code'], 'PURCHASE_DISABLED')

        # 1-click Admin POST turns Book Purchase back ON
        self.client.force_login(admin_user)
        toggle_on = self.client.post(changelist_url, {'_toggle_book_purchase': str(cfg.pk)})
        self.assertEqual(toggle_on.status_code, 302)
        cfg.refresh_from_db()
        self.assertTrue(cfg.book_purchase_enabled)
        self.assertContains(self.client.get(reverse('library:book_detail', kwargs={'slug': book.slug})), 'নতুন কপি কিনুন')

    def test_dynamic_library_fee_updates_book_detail_cart_rules_and_checkout(self):
        import json

        from apps.accounts.models import DeliveryAddress, User
        from apps.circulation.models import LoanOrder
        from apps.core.models import get_delivery_fee_config
        from apps.library.models import Book, Category

        member = User.objects.create_user(
            email='fee_member@sphotik.com',
            password='password123',
            full_name_bn='ফি টেস্ট সদস্য',
            membership_status=User.MembershipStatus.ACTIVE,
            borrow_limit_bdt=2000,
        )
        addr = DeliveryAddress.objects.create(
            user=member,
            label_bn='বাসা',
            division_bn='ঢাকা',
            district_bn='ঢাকা',
            area_bn='ধানমন্ডি',
            address_line_bn='রোড 5',
            phone='01711000001',
            is_default=True,
        )
        cat = Category.objects.create(name_bn='উপন্যাস', name_en='Novel')
        book = Book.objects.create(
            title_bn='শেষের কবিতা',
            author_bn='রবীন্দ্রনাথ ঠাকুর',
            category=cat,
            mrp=300,
            available_copies=2,
            total_copies=2,
        )

        cfg = get_delivery_fee_config()
        self.client.force_login(member)

        # Test changing library fee dynamically across 0, 2, and 15 BDT
        for fee in (0, 2, 15):
            cfg.service_fee_bdt = fee
            cfg.save()

            expected_bn = f'৳{fee}'

            # 1. Public API
            api_data = self.client.get(reverse('api_courier_fees')).json()['courier_fees']
            self.assertEqual(api_data['service_fee_bdt'], fee)
            self.assertEqual(api_data['library_fee_bdt'], fee)
            self.assertEqual(api_data['service_fee_bn'], expected_bn)

            # 2. Book detail CTA ALWAYS shows ৳0 (never exposes maintenance fee)
            detail_resp = self.client.get(reverse('library:book_detail', kwargs={'slug': book.slug}))
            self.assertContains(detail_resp, 'ধার নিয়ে পড়ুন · ৳0')
            self.assertNotContains(detail_resp, 'লাইব্রেরি মেইনটেন্যান্স ফি')

            # 3. Rules page does NOT expose maintenance fee
            rules_resp = self.client.get(reverse('rules'))
            self.assertNotContains(rules_resp, 'লাইব্রেরি মেইনটেন্যান্স ফি')

        # 4. Add borrow book to cart; when fee is 0, checkout hides maintenance fee line
        add_resp = self.client.post(
            reverse('circulation:api_cart_borrow_add'),
            data=json.dumps({'book_id': book.id}),
            content_type='application/json',
        )
        self.assertEqual(add_resp.status_code, 200)

        cfg.service_fee_bdt = 0
        cfg.save()
        co_zero = self.client.get(reverse('circulation:checkout'))
        self.assertEqual(co_zero.status_code, 200)
        self.assertEqual(co_zero.context['service_fee'], 0)
        self.assertNotContains(co_zero, 'লাইব্রেরি মেইনটেন্যান্স ফি')

        # 5. Set library maintenance fee to 2 BDT -> shown only at checkout billing & receipt and added to total
        cfg.service_fee_bdt = 2
        cfg.save()

        cart_data = self.client.get(reverse('circulation:api_cart_get')).json()['cart']
        self.assertEqual(cart_data['service_fee_bdt'], 2)
        self.assertEqual(cart_data['service_fee_bn'], '৳2')

        co_get = self.client.get(reverse('circulation:checkout'))
        self.assertEqual(co_get.status_code, 200)
        self.assertEqual(co_get.context['service_fee'], 2)
        self.assertContains(co_get, 'লাইব্রেরি মেইনটেন্যান্স ফি')
        self.assertContains(co_get, '৳2')

        co_post = self.client.post(reverse('circulation:checkout'), {
            'use_new_address': '0',
            'saved_address_id': str(addr.id),
            'courier_zone': 'dhaka_inside',
            'payment_method': 'cod',
        })
        self.assertEqual(co_post.status_code, 302)

        order = LoanOrder.objects.get(user=member)
        self.assertEqual(order.service_fee_bdt, 2)
        self.assertEqual(order.total_payable_bdt, 2 + cfg.courier_dhaka_inside_bdt)

        receipt = self.client.get(reverse('circulation:checkout_success', kwargs={'order_code': order.order_code}))
        self.assertEqual(receipt.status_code, 200)
        self.assertContains(receipt, 'লাইব্রেরি মেইনটেন্যান্স ফি')
        self.assertContains(receipt, '৳2')
