import json
from datetime import timedelta

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import DeliveryAddress, User
from apps.circulation.models import LoanOrder, PurchasedBookItem
from apps.library.models import Book


class CirculationCartStep7Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_sphotik', verbosity=0)

    def _post_json(self, url_name, payload):
        return self.client.post(
            reverse(url_name),
            data=json.dumps(payload),
            content_type='application/json',
        )

    def test_guest_and_pending_cannot_add_to_cart(self):
        book = Book.objects.get(slug='jodyopi-amar-guru')
        r_guest = self._post_json('circulation:api_cart_borrow_add', {'book_id': book.id})
        self.assertEqual(r_guest.status_code, 401)
        self.assertEqual(r_guest.json()['code'], 'LOGIN_REQUIRED')

        pending = User.objects.get(email='tasnim@sphotik.com')
        self.client.force_login(pending)
        r_pend = self._post_json('circulation:api_cart_borrow_add', {'book_id': book.id})
        self.assertEqual(r_pend.status_code, 400)
        self.assertEqual(r_pend.json()['code'], 'MEMBERSHIP_PENDING')

    def test_strict_borrow_limits_and_buy_new_enforcement(self):
        active = User.objects.get(email='rafiul@sphotik.com')  # limit = ৳1,500, max 5 books
        self.client.force_login(active)

        guru = Book.objects.get(slug='jodyopi-amar-guru')        # MRP 320, avail 3, buyable
        putul = Book.objects.get(slug='putulnacher-itikotha')    # avail 0
        golpo = Book.objects.get(slug='golpoguchho')             # MRP 780, avail 2
        khowab = Book.objects.get(slug='khowabnama')             # MRP 620, avail 1
        shonkho = Book.objects.get(slug='shonkhonil-karagar')    # can_buy_new=False

        # 1. Unavailable book blocked
        r_unavail = self._post_json('circulation:api_cart_borrow_add', {'book_id': putul.id})
        self.assertEqual(r_unavail.status_code, 400)
        self.assertEqual(r_unavail.json()['code'], 'UNAVAILABLE')

        # 2. Not-for-sale book blocked
        r_nfs = self._post_json('circulation:api_cart_buy_add', {'book_id': shonkho.id})
        self.assertEqual(r_nfs.status_code, 400)
        self.assertEqual(r_nfs.json()['code'], 'NOT_FOR_SALE')

        # 3. Add guru (320) + golpo (780) = 1100 <= 1500 -> OK
        self.assertEqual(self._post_json('circulation:api_cart_borrow_add', {'book_id': guru.id}).status_code, 200)
        self.assertEqual(self._post_json('circulation:api_cart_borrow_add', {'book_id': golpo.id}).status_code, 200)

        # 4. Adding khowab (620) -> 1720 > 1500 -> LIMIT_EXCEEDED
        r_limit = self._post_json('circulation:api_cart_borrow_add', {'book_id': khowab.id})
        self.assertEqual(r_limit.status_code, 400)
        self.assertEqual(r_limit.json()['code'], 'LIMIT_EXCEEDED')

        # 5. Now buy-new succeeds with ৳0 extra delivery & quantity update works
        r_buy = self._post_json('circulation:api_cart_buy_add', {'book_id': guru.id, 'quantity': 1})
        self.assertEqual(r_buy.status_code, 200)
        self.assertEqual(r_buy.json()['cart']['buy_subtotal_bdt'], 256)

        r_inc = self._post_json('circulation:api_cart_buy_update', {'book_id': guru.id, 'delta': 1})
        self.assertEqual(r_inc.json()['cart']['buy_subtotal_bdt'], 512)
        self.assertEqual(r_inc.json()['cart']['service_fee_bdt'], 1)
        self.assertEqual(r_inc.json()['cart']['total_count'], 4)  # 2 borrow + 2 buy qty

        # 6. Removing both borrow books leaves a valid buy-only cart (can still checkout!)
        self._post_json('circulation:api_cart_borrow_remove', {'book_id': guru.id})
        r_rm = self._post_json('circulation:api_cart_borrow_remove', {'book_id': golpo.id})
        self.assertFalse(r_rm.json()['cart']['needs_borrow_notice'])
        self.assertTrue(r_rm.json()['cart']['is_buy_only'])
        self.assertTrue(r_rm.json()['cart']['can_checkout'])

    def test_max_five_books_cap_enforced(self):
        rich_member = User.objects.create_user(
            email='max5@sphotik.com',
            password='password123',
            full_name_bn='পাঠক পাঁচ',
            membership_status=User.MembershipStatus.ACTIVE,
            borrow_limit_bdt=3000,
            membership_started_at=timezone.now(),
            membership_expires_at=timezone.now() + timedelta(days=365),
        )
        self.client.force_login(rich_member)

        cheap_avail = list(Book.objects.filter(available_copies__gt=0).order_by('mrp')[:6])
        for b in cheap_avail[:5]:
            r = self._post_json('circulation:api_cart_borrow_add', {'book_id': b.id})
            self.assertEqual(r.status_code, 200)

        r_sixth = self._post_json('circulation:api_cart_borrow_add', {'book_id': cheap_avail[5].id})
        self.assertEqual(r_sixth.status_code, 400)
        self.assertEqual(r_sixth.json()['code'], 'MAX_BOOKS_REACHED')

    def test_atomic_checkout_decrements_stock_and_clears_cart(self):
        active = User.objects.get(email='rafiul@sphotik.com')
        self.client.force_login(active)

        guru = Book.objects.get(slug='jodyopi-amar-guru')  # avail 3, MRP 320, sale 256
        padma = Book.objects.get(slug='padma-nadir-majhi')  # avail 4, MRP 280
        orig_guru_avail = guru.available_copies
        orig_padma_avail = padma.available_copies

        self._post_json('circulation:api_cart_borrow_add', {'book_id': guru.id})
        self._post_json('circulation:api_cart_borrow_add', {'book_id': padma.id})
        self._post_json('circulation:api_cart_buy_add', {'book_id': guru.id, 'quantity': 2})

        addr = DeliveryAddress.objects.filter(user=active).first()
        resp = self.client.post(reverse('circulation:checkout'), {
            'use_new_address': '0',
            'saved_address_id': str(addr.id),
            'courier_zone': 'dhaka_outside',
            'payment_method': 'cod',
        })
        self.assertEqual(resp.status_code, 302)

        order = LoanOrder.objects.get(user=active)
        self.assertEqual(order.service_fee_bdt, 1)
        self.assertEqual(order.courier_fee_bdt, 230)
        self.assertEqual(order.buy_subtotal_bdt, 512)
        self.assertEqual(order.total_payable_bdt, 743)
        self.assertEqual(order.borrowed_books.count(), 2)
        self.assertEqual(PurchasedBookItem.objects.filter(order=order, delivery_fee_bdt=0).count(), 1)

        # Stock atomically decremented
        guru.refresh_from_db()
        padma.refresh_from_db()
        self.assertEqual(guru.available_copies, orig_guru_avail - 1)
        self.assertEqual(padma.available_copies, orig_padma_avail - 1)

        # Cart cleared
        cart_resp = self.client.get(reverse('circulation:api_cart_get')).json()['cart']
        self.assertEqual(cart_resp['total_count'], 0)

        # Success receipt renders
        r_succ = self.client.get(reverse('circulation:checkout_success', kwargs={'order_code': order.order_code}))
        self.assertEqual(r_succ.status_code, 200)
        self.assertContains(r_succ, '৳743')

    def test_checkout_blocks_if_last_copy_ran_out_before_confirm(self):
        active = User.objects.get(email='rafiul@sphotik.com')
        self.client.force_login(active)
        khowab = Book.objects.get(slug='khowabnama')  # avail 1

        self._post_json('circulation:api_cart_borrow_add', {'book_id': khowab.id})
        # Simulate another reader taking the last copy right before checkout
        khowab.available_copies = 0
        khowab.save()

        addr = DeliveryAddress.objects.filter(user=active).first()
        resp = self.client.post(reverse('circulation:checkout'), {
            'use_new_address': '0',
            'saved_address_id': str(addr.id),
            'courier_zone': 'dhaka_inside',
            'payment_method': 'cod',
        })
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'শেষ হয়ে গেছে')
        self.assertEqual(LoanOrder.objects.filter(user=active).count(), 0)

    def test_return_pickup_and_loan_renewal_requests(self):
        from apps.circulation.models import LoanRenewalRequest, ReturnPickupRequest

        active = User.objects.get(email='rafiul@sphotik.com')
        self.client.force_login(active)
        guru = Book.objects.get(slug='jodyopi-amar-guru')
        self._post_json('circulation:api_cart_borrow_add', {'book_id': guru.id})
        addr = DeliveryAddress.objects.filter(user=active).first()
        self.client.post(reverse('circulation:checkout'), {
            'use_new_address': '0',
            'saved_address_id': str(addr.id),
            'courier_zone': 'dhaka_inside',
            'payment_method': 'cod',
        })
        order = LoanOrder.objects.get(user=active)

        # Request renewal
        r_ren = self.client.post(
            reverse('circulation:request_loan_renewal', kwargs={'order_code': order.order_code}),
            {'requested_extra_days': '15', 'note_bn': 'আরও কিছু দিন দরকার'},
        )
        self.assertRedirects(r_ren, reverse('accounts:profile'))
        self.assertEqual(LoanRenewalRequest.objects.filter(order=order, requested_extra_days=15).count(), 1)

        # Request return pickup -> transitions order to step 4 (return_requested)
        r_ret = self.client.post(
            reverse('circulation:request_return_pickup', kwargs={'order_code': order.order_code}),
            {
                'preferred_date': '2026-12-28',
                'time_slot_bn': 'দুপুর ২টা – সন্ধ্যা ৬টা',
                'pickup_address_bn': 'ধানমন্ডি, ঢাকা',
            },
        )
        self.assertRedirects(r_ret, reverse('accounts:profile'))
        order.refresh_from_db()
        self.assertEqual(order.status, LoanOrder.Status.RETURN_REQUESTED)
        self.assertEqual(order.step_index, 4)
        self.assertTrue(ReturnPickupRequest.objects.filter(order=order).exists())

    def test_admin_order_lifecycle_renewal_and_idempotent_stock_restore(self):
        from django.contrib import admin as django_admin

        from apps.circulation.models import Cart, LoanRenewalRequest, ReturnPickupRequest
        from apps.circulation.services import (
            approve_renewal_request,
            assign_return_courier,
            complete_order_and_restore_stock,
            mark_order_delivered,
            mark_order_dispatched,
        )

        # Unified Admin check: ONLY LoanOrder is registered under Circulation & Orders
        self.assertIn(LoanOrder, django_admin.site._registry)
        self.assertNotIn(Cart, django_admin.site._registry)
        self.assertNotIn(PurchasedBookItem, django_admin.site._registry)
        self.assertNotIn(ReturnPickupRequest, django_admin.site._registry)
        self.assertNotIn(LoanRenewalRequest, django_admin.site._registry)

        active = User.objects.get(email='rafiul@sphotik.com')
        self.client.force_login(active)
        guru = Book.objects.get(slug='jodyopi-amar-guru')
        orig_avail = guru.available_copies

        self._post_json('circulation:api_cart_borrow_add', {'book_id': guru.id})
        self._post_json('circulation:api_cart_buy_add', {'book_id': guru.id, 'quantity': 1})
        addr = DeliveryAddress.objects.filter(user=active).first()
        self.client.post(reverse('circulation:checkout'), {
            'use_new_address': '0',
            'saved_address_id': str(addr.id),
            'courier_zone': 'dhaka_inside',
            'payment_method': 'cod',
        })
        order = LoanOrder.objects.get(user=active)
        guru.refresh_from_db()
        self.assertEqual(guru.available_copies, orig_avail - 1)

        # Stage 2: Dispatch
        mark_order_dispatched(order, tracking_info='Steadfast #SF-1001')
        order.refresh_from_db()
        self.assertEqual(order.step_index, 2)
        self.assertIsNotNone(order.dispatched_at)

        # Stage 3: Deliver -> 30-day due date
        mark_order_delivered(order)
        order.refresh_from_db()
        self.assertEqual(order.step_index, 3)
        base_due = order.due_date

        # Approve +15 day renewal -> extends due_date by 15 days
        ren = LoanRenewalRequest.objects.create(order=order, requested_extra_days=15)
        approve_renewal_request(ren)
        order.refresh_from_db()
        ren.refresh_from_db()
        self.assertEqual(ren.status, LoanRenewalRequest.Status.APPROVED)
        self.assertEqual(order.due_date, base_due + timedelta(days=15))

        # Stage 4: Return request + Assign Return Courier ID
        ReturnPickupRequest.objects.create(
            order=order, preferred_date=timezone.localdate(), pickup_address_bn='ঢাকা',
        )
        assign_return_courier(order, return_courier_id='PT-909', return_courier_info='Pathao Pickup #PT-909')
        order.refresh_from_db()
        self.assertEqual(order.step_index, 5)
        self.assertEqual(order.return_courier_id, 'PT-909')
        self.assertEqual(order.status, LoanOrder.Status.RETURN_COURIER_ASSIGNED)
        self.assertEqual(order.return_pickup.status, ReturnPickupRequest.Status.SCHEDULED)

        # Member sees the return courier ID & parcel instruction on their profile
        self.client.force_login(active)
        prof_resp = self.client.get(reverse('accounts:profile'))
        self.assertContains(prof_resp, 'PT-909')
        self.assertContains(prof_resp, 'পার্সেলের গায়ে')

        # Test unified Django Admin changelist, filters, change view, and one-click advance to Step 5
        admin_user = User.objects.get(username='admin')
        self.client.force_login(admin_user)
        changelist_url = reverse('admin:circulation_loanorder_changelist')

        today_iso = timezone.localdate().isoformat()
        for query in (
            '',
            '?stage=return_courier_assigned',
            '?time_range=today',
            f'?ordered_from={today_iso}&ordered_to={today_iso}&payment_method=cod&courier_zone=dhaka_inside',
            '?attention=returning',
            '?attention=active',
            '?renewal=approved',
            '?due_status=overdue',
            '?due_status=due_3d',
            '?due_status=needs_call',
            '?order_type=loan_and_purchase',
        ):
            resp = self.client.get(changelist_url + query)
            self.assertEqual(resp.status_code, 200)
            if query in (
                '',
                '?stage=return_courier_assigned',
                '?time_range=today',
                f'?ordered_from={today_iso}&ordered_to={today_iso}&payment_method=cod&courier_zone=dhaka_inside',
                '?attention=returning',
                '?attention=active',
                '?renewal=approved',
                '?order_type=loan_and_purchase',
            ):
                self.assertContains(resp, order.order_code)

        change_url = reverse('admin:circulation_loanorder_change', args=[order.pk])
        self.assertEqual(self.client.get(change_url).status_code, 200)

        # One-click advance button on changelist -> Step 5 (Returned to Library + restore stock)
        adv_resp = self.client.post(changelist_url, {'_advance_order': f'{order.pk}:completed'})
        self.assertEqual(adv_resp.status_code, 302)

        # Calling complete a second time stays idempotent (never over-increments stock)
        complete_order_and_restore_stock(order)
        order.refresh_from_db()
        guru.refresh_from_db()
        self.assertEqual(order.step_index, 6)
        self.assertEqual(guru.available_copies, orig_avail)
        self.assertEqual(order.return_pickup.status, ReturnPickupRequest.Status.PICKED_UP)

        # Verify changelist does not nest forms & Delete selected action works cleanly
        cl_html = self.client.get(changelist_url).content.decode('utf-8')
        self.assertLess(cl_html.index('id="sphotikAdvFilterForm"'), cl_html.index('id="changelist-form"'))
        del_confirm = self.client.post(changelist_url, {
            'action': 'delete_selected',
            '_selected_action': [str(order.pk)],
        })
        self.assertEqual(del_confirm.status_code, 200)
        del_done = self.client.post(changelist_url, {
            'action': 'delete_selected',
            '_selected_action': [str(order.pk)],
            'post': 'yes',
        })
        self.assertEqual(del_done.status_code, 302)
        self.assertFalse(LoanOrder.objects.filter(pk=order.pk).exists())

    def test_auto_reading_after_5_days_and_admin_manual_due_extension(self):
        from apps.circulation.services import (
            extend_order_due_date,
            mark_order_dispatched,
            sync_auto_reading_orders,
        )

        active = User.objects.get(email='rafiul@sphotik.com')
        self.client.force_login(active)
        guru = Book.objects.get(slug='jodyopi-amar-guru')
        addr = DeliveryAddress.objects.filter(user=active).first()

        self._post_json('circulation:api_cart_borrow_add', {'book_id': guru.id})
        self.client.post(reverse('circulation:checkout'), {
            'use_new_address': '0',
            'saved_address_id': str(addr.id),
            'courier_zone': 'dhaka_inside',
            'payment_method': 'cod',
        })
        order = LoanOrder.objects.get(user=active)
        # Step 1: Order Confirmed -> 30-day due_date has NOT started yet
        self.assertEqual(order.step_index, 1)
        self.assertIsNone(order.due_date)

        # Step 2: Dispatched -> still no due_date for the first 4 days
        mark_order_dispatched(order)
        order.refresh_from_db()
        self.assertEqual(order.step_index, 2)
        self.assertIsNone(order.due_date)

        four_days_ago = timezone.now() - timedelta(days=4)
        LoanOrder.objects.filter(pk=order.pk).update(dispatched_at=four_days_ago)
        self.assertEqual(sync_auto_reading_orders(user=active), 0)
        order.refresh_from_db()
        self.assertEqual(order.status, LoanOrder.Status.DISPATCHED)

        # Exactly 5 days after dispatch -> automatically becomes Step 3 (Reading Active) + 30-day due_date
        five_days_ago = timezone.now() - timedelta(days=5, minutes=1)
        LoanOrder.objects.filter(pk=order.pk).update(dispatched_at=five_days_ago)
        prof_resp = self.client.get(reverse('accounts:profile'))
        self.assertEqual(prof_resp.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, LoanOrder.Status.DELIVERED)
        self.assertEqual(order.step_index, 3)
        expected_start_date = timezone.localtime(five_days_ago + timedelta(days=5)).date()
        self.assertEqual(order.due_date, expected_start_date + timedelta(days=30))

        # Admin extends due date directly (without member submitting a renewal request)
        base_due = order.due_date
        extend_order_due_date(order, 10)
        order.refresh_from_db()
        self.assertEqual(order.due_date, base_due + timedelta(days=10))

        # Deleting an unreturned order via Django Admin restores its borrowed book copy automatically
        guru.refresh_from_db()
        stock_while_out = guru.available_copies
        admin_user = User.objects.get(username='admin')
        self.client.force_login(admin_user)
        changelist_url = reverse('admin:circulation_loanorder_changelist')
        self.client.post(changelist_url, {
            'action': 'delete_selected',
            '_selected_action': [str(order.pk)],
            'post': 'yes',
        })
        guru.refresh_from_db()
        self.assertEqual(guru.available_copies, stock_while_out + 1)

    def test_purchase_only_order_3_step_tracker_and_auto_delivered_after_5_days(self):
        from apps.circulation.services import mark_order_dispatched, sync_auto_reading_orders

        normal_user = User.objects.create_user(
            email='buyer3step@sphotik.com',
            phone='01744556677',
            password='password123',
            full_name_bn='সাদিয়া আফরিন',
            email_verified=True,
        )
        self.client.force_login(normal_user)
        guru = Book.objects.get(slug='jodyopi-amar-guru')

        self._post_json('circulation:api_cart_buy_add', {'book_id': guru.id, 'quantity': 1})
        self.client.post(reverse('circulation:checkout'), {
            'use_new_address': '1',
            'delivery_name_bn': 'সাদিয়া আফরিন',
            'phone': '01744556677',
            'division_bn': 'ঢাকা',
            'district_bn': 'ঢাকা',
            'area_bn': 'ধানমন্ডি',
            'address_line_bn': 'রোড ৪',
            'courier_zone': 'dhaka_inside',
            'payment_method': 'cod',
        })
        order = LoanOrder.objects.get(user=normal_user)
        self.assertEqual(order.status, LoanOrder.Status.RECEIVED)
        self.assertFalse(order.borrowed_books.exists())

        # Step 1 visible on profile
        r1 = self.client.get(reverse('accounts:profile'))
        self.assertEqual(r1.status_code, 200)
        self.assertContains(r1, 'চলমান বই ক্রয়ের অর্ডার')
        self.assertContains(r1, order.order_code)

        # Step 2: Dispatched -> still active for first 4 days
        mark_order_dispatched(order, tracking_info='SF-7711')
        LoanOrder.objects.filter(pk=order.pk).update(dispatched_at=timezone.now() - timedelta(days=4))
        self.assertEqual(sync_auto_reading_orders(user=normal_user), 0)
        order.refresh_from_db()
        self.assertEqual(order.status, LoanOrder.Status.DISPATCHED)

        # Step 3: Exactly 5 days after dispatch -> auto-marked Delivered (COMPLETED)
        LoanOrder.objects.filter(pk=order.pk).update(dispatched_at=timezone.now() - timedelta(days=5, minutes=2))
        r3 = self.client.get(reverse('accounts:profile'))
        self.assertEqual(r3.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, LoanOrder.Status.COMPLETED)
        self.assertIsNotNone(order.delivered_at)
        self.assertIsNotNone(order.completed_at)
        self.assertNotContains(r3, 'চলমান বই ক্রয়ের অর্ডার')
        self.assertContains(r3, guru.title_bn)

    def test_cannot_borrow_new_books_until_active_loan_returned(self):
        from apps.circulation.services import (
            assign_return_courier,
            complete_order_and_restore_stock,
            mark_order_delivered,
            mark_order_dispatched,
        )

        active = User.objects.get(email='rafiul@sphotik.com')
        self.client.force_login(active)

        guru = Book.objects.get(slug='jodyopi-amar-guru')
        padma = Book.objects.get(slug='padma-nadir-majhi')

        # 1. Borrow first book & checkout
        self.assertEqual(self._post_json('circulation:api_cart_borrow_add', {'book_id': guru.id}).status_code, 200)
        addr = DeliveryAddress.objects.filter(user=active).first()
        self.client.post(reverse('circulation:checkout'), {
            'use_new_address': '0',
            'saved_address_id': str(addr.id),
            'courier_zone': 'dhaka_inside',
            'payment_method': 'cod',
        })
        order = LoanOrder.objects.get(user=active)

        # 2. Blocked at every unreturned stage (received, dispatched, delivered, return_courier_assigned)
        for advance_fn in (None, mark_order_dispatched, mark_order_delivered, assign_return_courier):
            if advance_fn:
                advance_fn(order)
            r_block = self._post_json('circulation:api_cart_borrow_add', {'book_id': padma.id})
            self.assertEqual(r_block.status_code, 400)
            self.assertEqual(r_block.json()['code'], 'RETURN_EXISTING_LOAN_FIRST')

        # 3. Once returned to library (COMPLETED), borrowing unlocks immediately
        complete_order_and_restore_stock(order)
        r_ok = self._post_json('circulation:api_cart_borrow_add', {'book_id': padma.id})
        self.assertEqual(r_ok.status_code, 200)

    def test_account_required_for_all_orders_and_unified_admin_role_badges(self):
        from django.test import Client

        from apps.core.models import get_effective_rules

        guru = Book.objects.get(slug='jodyopi-amar-guru')  # sale_price = 256
        rules = get_effective_rules()

        # 1. Guest (unauthenticated) can add buy-new book to session cart, but checkout requires login/account
        client = Client()
        r_add = client.post(
            reverse('circulation:api_cart_buy_add'),
            data=json.dumps({'book_id': guru.id, 'quantity': 2}),
            content_type='application/json',
        )
        self.assertEqual(r_add.status_code, 200)
        self.assertEqual(r_add.json()['cart']['total_count'], 2)

        r_co_guest = client.get(reverse('circulation:checkout'))
        self.assertEqual(r_co_guest.status_code, 200)
        self.assertContains(r_co_guest, 'অর্ডার করতে লগইন বা অ্যাকাউন্ট তৈরি করুন')
        self.assertContains(r_co_guest, '/signup/?next=/checkout/')

        # Posting to checkout while logged out MUST NOT create any order
        client.post(reverse('circulation:checkout'), {
            'use_new_address': '1',
            'delivery_name_bn': 'অতিথি পাঠক',
            'phone': '01711009988',
            'area_bn': 'ধানমন্ডি',
            'address_line_bn': 'রোড 7',
            'courier_zone': 'dhaka_inside',
            'payment_method': 'cod',
        })
        self.assertEqual(LoanOrder.objects.count(), 0)

        # 2. Same browser logs in as Normal User (not active library member) -> session cart merges & order succeeds
        normal_user = User.objects.get(email='tasnim@sphotik.com')
        client.force_login(normal_user)

        r_co_normal = client.post(reverse('circulation:checkout'), {
            'use_new_address': '1',
            'delivery_name_bn': 'তাসনিম নন-মেম্বার',
            'phone': '01812000111',
            'whatsapp': '01812000111',
            'division_bn': 'চট্টগ্রাম',
            'district_bn': 'চট্টগ্রাম',
            'area_bn': 'নাসিরাবাদ',
            'address_line_bn': 'রোড 2',
            'courier_zone': 'dhaka_outside',
            'payment_method': 'cod',
        })
        self.assertEqual(r_co_normal.status_code, 302)

        normal_order = LoanOrder.objects.get(user=normal_user)
        self.assertFalse(normal_order.is_member_order)
        self.assertEqual(normal_order.service_fee_bdt, 0)
        self.assertEqual(normal_order.courier_fee_bdt, rules['COURIER_DHAKA_OUTSIDE_SEND_BDT'])
        self.assertEqual(
            normal_order.total_payable_bdt,
            guru.sale_price * 2 + rules['COURIER_DHAKA_OUTSIDE_SEND_BDT'],
        )
        self.assertEqual(normal_order.purchased_items.count(), 1)
        self.assertEqual(normal_order.borrowed_books.count(), 0)

        # 3. Active Library Member places a standalone buy-only order -> is_member_order=True, one-way delivery
        active = User.objects.get(email='rafiul@sphotik.com')
        member_client = Client()
        member_client.force_login(active)
        self.assertEqual(
            member_client.post(
                reverse('circulation:api_cart_buy_add'),
                data=json.dumps({'book_id': guru.id, 'quantity': 1}),
                content_type='application/json',
            ).status_code,
            200,
        )
        addr = DeliveryAddress.objects.filter(user=active).first()
        r_mem_co = member_client.post(reverse('circulation:checkout'), {
            'use_new_address': '0',
            'saved_address_id': str(addr.id),
            'courier_zone': 'dhaka_inside',
            'payment_method': 'cod',
        })
        self.assertEqual(r_mem_co.status_code, 302)
        member_buy_order = LoanOrder.objects.get(user=active)
        self.assertTrue(member_buy_order.is_member_order)
        self.assertEqual(member_buy_order.service_fee_bdt, 0)
        self.assertEqual(member_buy_order.courier_fee_bdt, rules['COURIER_DHAKA_INSIDE_SEND_BDT'])
        self.assertIsNone(member_buy_order.due_date)

        # Profile does NOT confuse member's buy-only order with an active loan
        prof = member_client.get(reverse('accounts:profile'))
        self.assertEqual(prof.status_code, 200)
        self.assertIsNone(prof.context['active_loan'])

        # 4. Unified Django Admin shows ALL orders in one place with clear Active Member vs Normal User badges & filter
        admin_user = User.objects.get(username='admin')
        admin_client = Client()
        admin_client.force_login(admin_user)

        changelist_url = reverse('admin:circulation_loanorder_changelist')
        all_resp = admin_client.get(changelist_url)
        self.assertEqual(all_resp.status_code, 200)
        self.assertContains(all_resp, member_buy_order.order_code)
        self.assertContains(all_resp, normal_order.order_code)
        self.assertContains(all_resp, 'Active Member')
        self.assertContains(all_resp, 'Normal User')

        member_only_resp = admin_client.get(changelist_url + '?buyer_role=member')
        self.assertContains(member_only_resp, member_buy_order.order_code)
        self.assertNotContains(member_only_resp, normal_order.order_code)

        normal_only_resp = admin_client.get(changelist_url + '?buyer_role=normal_user')
        self.assertContains(normal_only_resp, normal_order.order_code)
        self.assertNotContains(normal_only_resp, member_buy_order.order_code)

        # Opening a purchase-only order in Admin change view ONLY shows the 3 clean purchase stages
        normal_change_resp = admin_client.get(reverse('admin:circulation_loanorder_change', args=[normal_order.pk]))
        self.assertEqual(normal_change_resp.status_code, 200)
        self.assertContains(normal_change_resp, 'Delivered (ডেলিভারি সম্পন্ন)')
        self.assertNotContains(normal_change_resp, 'ফেরত পিকআপ অনুরোধ গৃহীত')

        # 1-click Dispatch & Mark Delivered works right from unified changelist
        self.assertEqual(admin_client.post(changelist_url, {'_advance_order': f'{normal_order.pk}:dispatched'}).status_code, 302)
        normal_order.refresh_from_db()
        self.assertEqual(normal_order.status, LoanOrder.Status.DISPATCHED)

        self.assertEqual(admin_client.post(changelist_url, {'_advance_order': f'{normal_order.pk}:completed'}).status_code, 302)
        normal_order.refresh_from_db()
        self.assertEqual(normal_order.status, LoanOrder.Status.COMPLETED)

    def test_separate_new_copy_selling_stock_and_library_stock(self):
        active = User.objects.get(email='rafiul@sphotik.com')
        self.client.force_login(active)

        guru = Book.objects.get(slug='jodyopi-amar-guru')
        orig_lib_total = guru.total_copies
        orig_lib_avail = guru.available_copies

        # Set independent physical selling stock = 2
        guru.new_copy_stock = 2
        guru.save(update_fields=['new_copy_stock'])

        # 1. Trying to add 3 new copies is blocked cleanly
        r_over = self._post_json('circulation:api_cart_buy_add', {'book_id': guru.id, 'quantity': 3})
        self.assertEqual(r_over.status_code, 400)
        self.assertEqual(r_over.json()['code'], 'INSUFFICIENT_STOCK')

        # 2. Adding 2 new copies succeeds & checkout atomically decrements new_copy_stock to 0
        #    without touching Library Stock (total_copies / available_copies)
        r_ok = self._post_json('circulation:api_cart_buy_add', {'book_id': guru.id, 'quantity': 2})
        self.assertEqual(r_ok.status_code, 200)

        addr = DeliveryAddress.objects.filter(user=active).first()
        r_co = self.client.post(reverse('circulation:checkout'), {
            'use_new_address': '0',
            'saved_address_id': str(addr.id),
            'courier_zone': 'dhaka_inside',
            'payment_method': 'cod',
        })
        self.assertEqual(r_co.status_code, 302)

        guru.refresh_from_db()
        self.assertEqual(guru.new_copy_stock, 0)
        self.assertFalse(guru.is_buyable_in_stock)
        # Library copies remain completely untouched!
        self.assertEqual(guru.total_copies, orig_lib_total)
        self.assertEqual(guru.available_copies, orig_lib_avail)

        # 3. Now out of stock: cart blocks new copy & book detail shows 'স্টকে নেই'
        r_oos = self._post_json('circulation:api_cart_buy_add', {'book_id': guru.id, 'quantity': 1})
        self.assertEqual(r_oos.status_code, 400)
        self.assertEqual(r_oos.json()['code'], 'OUT_OF_STOCK')

        detail_resp = self.client.get(reverse('library:book_detail', kwargs={'slug': guru.slug}))
        self.assertContains(detail_resp, 'স্টকে নেই')
        self.assertNotContains(detail_resp, 'নতুন কপি কিনুন')
