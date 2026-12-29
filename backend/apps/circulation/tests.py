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

        from apps.circulation.models import Cart, GuestBookOrder, LoanRenewalRequest, ReturnPickupRequest
        from apps.circulation.services import (
            approve_renewal_request,
            assign_return_courier,
            complete_order_and_restore_stock,
            mark_order_delivered,
            mark_order_dispatched,
        )

        # Separated Admin check: Member Orders (LoanOrder) + Non-Member Orders (GuestBookOrder)
        self.assertIn(LoanOrder, django_admin.site._registry)
        self.assertIn(GuestBookOrder, django_admin.site._registry)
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

        # Stage 4 -> Stage 5: Return request + Assign Return Courier
        ReturnPickupRequest.objects.create(
            order=order, preferred_date=timezone.localdate(), pickup_address_bn='ঢাকা',
        )
        assign_return_courier(order, return_courier_info='Pathao Pickup #PT-909')
        order.refresh_from_db()
        self.assertEqual(order.step_index, 5)
        self.assertEqual(order.status, LoanOrder.Status.RETURN_COURIER_ASSIGNED)
        self.assertEqual(order.return_pickup.status, ReturnPickupRequest.Status.SCHEDULED)

        # Test unified Django Admin changelist, filters, change view, and one-click advance to Stage 6
        admin_user = User.objects.get(username='admin')
        self.client.force_login(admin_user)
        changelist_url = reverse('admin:circulation_loanorder_changelist')

        for query in ('', '?stage=return_courier_assigned', '?time_range=today', '?attention=returning', '?order_type=loan_and_purchase'):
            resp = self.client.get(changelist_url + query)
            self.assertEqual(resp.status_code, 200)
            self.assertContains(resp, order.order_code)

        change_url = reverse('admin:circulation_loanorder_change', args=[order.pk])
        self.assertEqual(self.client.get(change_url).status_code, 200)

        # One-click advance button on changelist -> Stage 6 (Returned to Library + restore stock)
        adv_resp = self.client.post(changelist_url, {'_advance_order': f'{order.pk}:completed'})
        self.assertEqual(adv_resp.status_code, 302)

        # Calling complete a second time stays idempotent (never over-increments stock)
        complete_order_and_restore_stock(order)
        order.refresh_from_db()
        guru.refresh_from_db()
        self.assertEqual(order.step_index, 6)
        self.assertEqual(guru.available_copies, orig_avail)
        self.assertEqual(order.return_pickup.status, ReturnPickupRequest.Status.PICKED_UP)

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

    def test_guest_and_non_member_buy_orders_separate_from_member_orders(self):
        from django.test import Client

        from apps.core.models import get_effective_rules

        guru = Book.objects.get(slug='jodyopi-amar-guru')  # sale_price = 256
        rules = get_effective_rules()

        # 1. Guest (unauthenticated) adds book to buy cart, updates qty, and places order
        guest_client = Client()
        r_add = guest_client.post(
            reverse('circulation:api_cart_buy_add'),
            data=json.dumps({'book_id': guru.id, 'quantity': 1}),
            content_type='application/json',
        )
        self.assertEqual(r_add.status_code, 200)
        self.assertTrue(r_add.json()['cart']['can_checkout'])
        self.assertEqual(r_add.json()['cart']['total_count'], 1)

        r_inc = guest_client.post(
            reverse('circulation:api_cart_buy_update'),
            data=json.dumps({'book_id': guru.id, 'delta': 1}),
            content_type='application/json',
        )
        self.assertEqual(r_inc.json()['cart']['total_count'], 2)
        self.assertEqual(r_inc.json()['cart']['buy_subtotal_bdt'], guru.sale_price * 2)

        r_co_get = guest_client.get(reverse('circulation:checkout'))
        self.assertEqual(r_co_get.status_code, 200)
        self.assertContains(r_co_get, 'লগইন ছাড়াই সরাসরি অর্ডার করতে')

        r_co_post = guest_client.post(reverse('circulation:checkout'), {
            'use_new_address': '1',
            'delivery_name_bn': 'অতিথি পাঠক',
            'phone': '01711009988',
            'whatsapp': '01711009988',
            'division_bn': 'ঢাকা',
            'district_bn': 'ঢাকা',
            'area_bn': 'ধানমন্ডি',
            'address_line_bn': 'রোড 7, বাড়ি 12',
            'courier_zone': 'dhaka_inside',
            'payment_method': 'cod',
        })
        self.assertEqual(r_co_post.status_code, 302)

        guest_order = LoanOrder.objects.get(delivery_phone='01711009988')
        self.assertIsNone(guest_order.user)
        self.assertFalse(guest_order.is_member_order)
        self.assertEqual(guest_order.service_fee_bdt, 0)
        self.assertEqual(guest_order.courier_fee_bdt, rules['COURIER_DHAKA_INSIDE_SEND_BDT'])
        self.assertEqual(
            guest_order.total_payable_bdt,
            guru.sale_price * 2 + rules['COURIER_DHAKA_INSIDE_SEND_BDT'],
        )
        self.assertEqual(guest_order.purchased_items.count(), 1)
        self.assertEqual(guest_order.borrowed_books.count(), 0)

        # Guest cart cleared & guest can view own receipt via session, while stranger gets 404
        self.assertEqual(guest_client.get(reverse('circulation:api_cart_get')).json()['cart']['total_count'], 0)
        receipt_url = reverse('circulation:checkout_success', kwargs={'order_code': guest_order.order_code})
        self.assertEqual(guest_client.get(receipt_url).status_code, 200)
        self.assertEqual(Client().get(receipt_url).status_code, 404)

        # 2. Logged-in non-active user (pending) buys standalone -> also Non-Member Order (is_member_order=False)
        pending_user = User.objects.get(email='tasnim@sphotik.com')
        pending_client = Client()
        pending_client.force_login(pending_user)
        self.assertEqual(
            pending_client.post(
                reverse('circulation:api_cart_buy_add'),
                data=json.dumps({'book_id': guru.id, 'quantity': 1}),
                content_type='application/json',
            ).status_code,
            200,
        )
        r_pend_co = pending_client.post(reverse('circulation:checkout'), {
            'use_new_address': '1',
            'delivery_name_bn': 'তাসনিম নন-মেম্বার',
            'phone': '01812000111',
            'division_bn': 'চট্টগ্রাম',
            'district_bn': 'চট্টগ্রাম',
            'area_bn': 'নাসিরাবাদ',
            'address_line_bn': 'রোড 2',
            'courier_zone': 'dhaka_outside',
            'payment_method': 'cod',
        })
        self.assertEqual(r_pend_co.status_code, 302)
        pending_order = LoanOrder.objects.get(user=pending_user)
        self.assertFalse(pending_order.is_member_order)
        self.assertEqual(pending_order.service_fee_bdt, 0)
        self.assertEqual(pending_order.courier_fee_bdt, rules['COURIER_DHAKA_OUTSIDE_SEND_BDT'])

        # 3. Active member buys standalone -> Member Order (is_member_order=True), one-way delivery, not an active loan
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

        # 4. Django Admin cleanly separates Member Orders vs Non-Member Book Orders
        admin_user = User.objects.get(username='admin')
        admin_client = Client()
        admin_client.force_login(admin_user)

        member_admin_resp = admin_client.get(reverse('admin:circulation_loanorder_changelist'))
        self.assertEqual(member_admin_resp.status_code, 200)
        self.assertContains(member_admin_resp, member_buy_order.order_code)
        self.assertNotContains(member_admin_resp, guest_order.order_code)
        self.assertNotContains(member_admin_resp, pending_order.order_code)

        guest_admin_url = reverse('admin:circulation_guestbookorder_changelist')
        guest_admin_resp = admin_client.get(guest_admin_url)
        self.assertEqual(guest_admin_resp.status_code, 200)
        self.assertContains(guest_admin_resp, guest_order.order_code)
        self.assertContains(guest_admin_resp, pending_order.order_code)
        self.assertNotContains(guest_admin_resp, member_buy_order.order_code)

        # 1-click Dispatch & Mark Delivered on GuestBookOrderAdmin
        self.assertEqual(admin_client.post(guest_admin_url, {'_advance_guest_order': f'{guest_order.pk}:dispatched'}).status_code, 302)
        guest_order.refresh_from_db()
        self.assertEqual(guest_order.status, LoanOrder.Status.DISPATCHED)

        self.assertEqual(admin_client.post(guest_admin_url, {'_advance_guest_order': f'{guest_order.pk}:delivered'}).status_code, 302)
        guest_order.refresh_from_db()
        self.assertEqual(guest_order.status, LoanOrder.Status.COMPLETED)
