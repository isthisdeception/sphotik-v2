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

        # 2. Buy-new blocked without a borrow book
        r_buy_early = self._post_json('circulation:api_cart_buy_add', {'book_id': guru.id})
        self.assertEqual(r_buy_early.status_code, 400)
        self.assertEqual(r_buy_early.json()['code'], 'NEEDS_BORROW_ORDER')

        # 3. Not-for-sale book blocked
        r_nfs = self._post_json('circulation:api_cart_buy_add', {'book_id': shonkho.id})
        self.assertEqual(r_nfs.status_code, 400)
        self.assertEqual(r_nfs.json()['code'], 'NOT_FOR_SALE')

        # 4. Add guru (320) + golpo (780) = 1100 <= 1500 -> OK
        self.assertEqual(self._post_json('circulation:api_cart_borrow_add', {'book_id': guru.id}).status_code, 200)
        self.assertEqual(self._post_json('circulation:api_cart_borrow_add', {'book_id': golpo.id}).status_code, 200)

        # 5. Adding khowab (620) -> 1720 > 1500 -> LIMIT_EXCEEDED
        r_limit = self._post_json('circulation:api_cart_borrow_add', {'book_id': khowab.id})
        self.assertEqual(r_limit.status_code, 400)
        self.assertEqual(r_limit.json()['code'], 'LIMIT_EXCEEDED')

        # 6. Now buy-new succeeds with ৳0 extra delivery & quantity update works
        r_buy = self._post_json('circulation:api_cart_buy_add', {'book_id': guru.id, 'quantity': 1})
        self.assertEqual(r_buy.status_code, 200)
        self.assertEqual(r_buy.json()['cart']['buy_subtotal_bdt'], 256)

        r_inc = self._post_json('circulation:api_cart_buy_update', {'book_id': guru.id, 'delta': 1})
        self.assertEqual(r_inc.json()['cart']['buy_subtotal_bdt'], 512)
        self.assertEqual(r_inc.json()['cart']['service_fee_bdt'], 1)
        self.assertEqual(r_inc.json()['cart']['total_count'], 4)  # 2 borrow + 2 buy qty

        # 7. Removing both borrow books triggers needs_borrow_notice and disables checkout
        self._post_json('circulation:api_cart_borrow_remove', {'book_id': guru.id})
        r_rm = self._post_json('circulation:api_cart_borrow_remove', {'book_id': golpo.id})
        self.assertTrue(r_rm.json()['cart']['needs_borrow_notice'])
        self.assertFalse(r_rm.json()['cart']['can_checkout'])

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
        self.assertContains(r_succ, '৳৭৪৩')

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
