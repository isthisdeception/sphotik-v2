import json
from datetime import timedelta

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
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
