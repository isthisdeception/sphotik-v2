/* ==========================================================================
   SPHOTIK (স্ফটিক) — Unified Borrow + Buy-New Cart Offcanvas Controller
   Hydrates #cartOffcanvasBody and #cartOffcanvasFooter mounted by layout.js.
   ========================================================================== */

(function (global) {
  'use strict';

  function renderCart() {
    const store = global.SphotikStore;
    const layout = global.SphotikLayout;
    const data = global.SphotikData;
    const body = document.getElementById('cartOffcanvasBody');
    const footer = document.getElementById('cartOffcanvasFooter');
    if (!store || !layout || !data || !body || !footer) return;

    const state = store.getState();
    const user = store.getCurrentUser();
    const borrowBooks = store.getBorrowCartBooks();
    const buyItems = store.getBuyCartItems();
    const metrics = store.getBorrowCartMetrics();
    const rules = data.BUSINESS_RULES;

    if (borrowBooks.length === 0 && buyItems.length === 0) {
      body.innerHTML =
        '<div class="text-center py-5 px-3">' +
          '<i class="bi bi-bag text-muted-ink fs-2 d-block mb-2" aria-hidden="true"></i>' +
          '<p class="fw-medium mb-1">আপনার বইয়ের ব্যাগ খালি</p>' +
          '<p class="small text-muted-ink mb-4">লাইব্রেরি থেকে ধারের বই বাছাই করুন; চাইলে সাথে ডিসকাউন্টে নতুন কপিও যোগ করতে পারবেন।</p>' +
          '<a href="catalog.html" class="btn btn-sphotik-outline btn-sm btn-pill">লাইব্রেরি ঘুরে দেখুন</a>' +
        '</div>';

      footer.innerHTML =
        '<a href="catalog.html" class="btn btn-sphotik w-100 btn-pill">বই বাছাই করুন</a>';
      return;
    }

    let html = '';

    /* ---- Active Member Thin Limit Progress Indicators ---- */
    if (store.isActiveMember()) {
      const bookPct = metrics.maxBooks > 0 ? Math.min(100, Math.round((metrics.count / metrics.maxBooks) * 100)) : 0;
      const valPct = metrics.limitBDT > 0 ? Math.min(100, Math.round((metrics.totalValue / metrics.limitBDT) * 100)) : 0;

      html +=
        '<div class="p-3 bg-paper border rounded mb-3">' +
          '<div class="mb-2">' +
            '<div class="d-flex justify-content-between small mb-1">' +
              '<span class="text-muted-ink">বইয়ের সংখ্যা</span>' +
              '<span class="fw-semibold text-ink">' + store.toBnDigits(metrics.count) + ' / ' + store.toBnDigits(metrics.maxBooks) + 'টি</span>' +
            '</div>' +
            '<div class="progress sphotik-progress">' +
              '<div class="progress-bar" role="progressbar" style="width: ' + bookPct + '%" aria-valuenow="' + bookPct + '" aria-valuemin="0" aria-valuemax="100"></div>' +
            '</div>' +
          '</div>' +
          '<div>' +
            '<div class="d-flex justify-content-between small mb-1">' +
              '<span class="text-muted-ink">মূল্য সীমা</span>' +
              '<span class="fw-semibold text-ink">' + store.formatBDT(metrics.totalValue) + ' / ' + store.formatBDT(metrics.limitBDT) + '</span>' +
            '</div>' +
            '<div class="progress sphotik-progress">' +
              '<div class="progress-bar" role="progressbar" style="width: ' + valPct + '%" aria-valuenow="' + valPct + '" aria-valuemin="0" aria-valuemax="100"></div>' +
            '</div>' +
          '</div>' +
        '</div>';
    }

    /* ---- Smart Enforcement Notice if Buy-New exists without Borrow book ---- */
    const needsBorrowNotice = buyItems.length > 0 && borrowBooks.length === 0;
    if (needsBorrowNotice) {
      html +=
        '<div class="sphotik-notice-amber small mb-3">' +
          '<i class="bi bi-info-circle me-1" aria-hidden="true"></i>' +
          'নতুন বই ডিসকাউন্টে ও বিনামূল্যে ডেলিভারিতে পেতে অন্তত ১টি ধারের বই কার্টে যোগ করুন।' +
        '</div>';
    }

    /* ---- Section 1: ধারের বই (Borrow List) ---- */
    html +=
      '<div class="mb-4">' +
        '<div class="d-flex justify-content-between align-items-center mb-2">' +
          '<h3 class="h6 mb-0">ধারের বই (' + store.toBnDigits(borrowBooks.length) + 'টি)</h3>' +
          '<span class="small text-muted-ink">৩০ দিন · সেবা ফি ৳১</span>' +
        '</div>';

    if (borrowBooks.length === 0) {
      html +=
        '<div class="small text-muted-ink py-2 border-top border-bottom">' +
          'এখনো কোনো ধারের বই যোগ করা হয়নি। <a href="catalog.html" class="text-brand fw-medium">বই যোগ করুন</a>' +
        '</div>';
    } else {
      html += '<div class="border-top border-bottom">';
      html += borrowBooks.map(function (b) {
        return (
          '<div class="cart-item-row">' +
            '<div class="cart-thumb">' + layout.renderBookCover(b, { size: 'xs' }) + '</div>' +
            '<div class="flex-grow-1 min-w-0">' +
              '<a href="book.html?id=' + encodeURIComponent(b.id) + '" class="small fw-semibold text-ink d-block text-truncate">' +
                layout.escapeHtml(b.title_bn) +
              '</a>' +
              '<div class="small text-muted-ink text-truncate">' + layout.escapeHtml(b.author_bn) + '</div>' +
              '<div class="small text-muted-ink mt-1">সীমা গণনা: <strong class="text-ink">' + store.formatBDT(b.mrp) + '</strong></div>' +
            '</div>' +
            '<button type="button" class="btn btn-link btn-sm p-1 text-muted-ink" data-remove-borrow="' + b.id + '" aria-label="তালিকা থেকে সরান" title="সরান">' +
              '<i class="bi bi-trash3" aria-hidden="true"></i>' +
            '</button>' +
          '</div>'
        );
      }).join('');
      html += '</div>';
    }
    html += '</div>';

    /* ---- Section 2: নতুন কপি ক্রয় (Buy New List) ---- */
    if (buyItems.length > 0) {
      html +=
        '<div class="mb-3">' +
          '<div class="d-flex justify-content-between align-items-center mb-2">' +
            '<h3 class="h6 mb-0">নতুন কপি ক্রয়</h3>' +
            '<span class="sphotik-badge badge-sage" style="font-size: 0.7rem;">অতিরিক্ত ডেলিভারি চার্জ ৳০</span>' +
          '</div>' +
          '<div class="border-top border-bottom">' +
            buyItems.map(function (item) {
              const b = item.book;
              return (
                '<div class="cart-item-row">' +
                  '<div class="cart-thumb">' + layout.renderBookCover(b, { size: 'xs' }) + '</div>' +
                  '<div class="flex-grow-1 min-w-0">' +
                    '<a href="book.html?id=' + encodeURIComponent(b.id) + '" class="small fw-semibold text-ink d-block text-truncate">' +
                      layout.escapeHtml(b.title_bn) +
                    '</a>' +
                    '<div class="small mt-1">' +
                      '<span class="fw-semibold text-brand">' + store.formatBDT(b.sale_price) + '</span> ' +
                      '<span class="text-muted-ink text-decoration-line-through" style="font-size: 0.78rem;">' + store.formatBDT(b.mrp) + '</span>' +
                    '</div>' +
                    '<div class="mt-2 d-flex align-items-center gap-2">' +
                      '<div class="qty-stepper">' +
                        '<button type="button" data-buy-qty-dec="' + b.id + '" aria-label="সংখ্যা কমান">−</button>' +
                        '<span>' + store.toBnDigits(item.qty) + '</span>' +
                        '<button type="button" data-buy-qty-inc="' + b.id + '" aria-label="সংখ্যা বাড়ান">+</button>' +
                      '</div>' +
                      '<span class="small text-muted-ink">= ' + store.formatBDT(item.subtotal) + '</span>' +
                    '</div>' +
                  '</div>' +
                  '<button type="button" class="btn btn-link btn-sm p-1 text-muted-ink" data-remove-buy="' + b.id + '" aria-label="কার্ট থেকে সরান" title="সরান">' +
                    '<i class="bi bi-trash3" aria-hidden="true"></i>' +
                  '</button>' +
                '</div>'
              );
            }).join('') +
          '</div>' +
        '</div>';
    }

    body.innerHTML = html;

    /* ---- Cart Footer Quick Total Preview & Checkout CTA ---- */
    const serviceFee = borrowBooks.length > 0 ? rules.SERVICE_FEE_BDT : 0;
    const buySubtotal = buyItems.reduce(function (sum, i) { return sum + i.subtotal; }, 0);
    const preCourierTotal = serviceFee + buySubtotal;
    const canProceed = store.isActiveMember() && (borrowBooks.length > 0 || Boolean(state.activeLoan));

    footer.innerHTML =
      '<div class="small mb-3">' +
        (borrowBooks.length > 0
          ? '<div class="d-flex justify-content-between text-muted-ink mb-1"><span>লাইব্রেরি সেবা ফি</span><span class="text-ink fw-medium">' + store.formatBDT(serviceFee) + '</span></div>'
          : '') +
        (buyItems.length > 0
          ? '<div class="d-flex justify-content-between text-muted-ink mb-1"><span>নতুন বইয়ের মূল্য (ডেলিভারি ৳০)</span><span class="text-ink fw-medium">' + store.formatBDT(buySubtotal) + '</span></div>'
          : '') +
        '<div class="d-flex justify-content-between text-muted-ink mb-2"><span>কুরিয়ার চার্জ (যাওয়া-আসা)</span><span>চেকআউটে যুক্ত হবে</span></div>' +
        '<div class="d-flex justify-content-between fw-semibold pt-2 border-top text-ink">' +
          '<span>প্রাথমিক মোট</span>' +
          '<span>' + store.formatBDT(preCourierTotal) + ' + কুরিয়ার</span>' +
        '</div>' +
      '</div>' +
      (canProceed
        ? '<a href="checkout.html" class="btn btn-sphotik w-100 btn-pill">চেকআউটে যান <i class="bi bi-arrow-right-short" aria-hidden="true"></i></a>'
        : '<a href="' + (user.logged_in ? 'catalog.html' : 'membership.html') + '" class="btn btn-sphotik-outline w-100 btn-pill">' +
            (user.logged_in ? 'আগে অন্তত ১টি ধারের বই যোগ করুন' : 'চেকআউট করতে সদস্য হোন') +
          '</a>');

    /* ---- Bind Item Actions ---- */
    body.querySelectorAll('[data-remove-borrow]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        store.removeFromBorrowCart(Number(btn.getAttribute('data-remove-borrow')));
        layout.showToast('ধারের তালিকা থেকে বইটি সরানো হয়েছে।', 'info');
      });
    });

    body.querySelectorAll('[data-remove-buy]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        store.removeFromBuyCart(Number(btn.getAttribute('data-remove-buy')));
        layout.showToast('নতুন কপি কার্ট থেকে সরানো হয়েছে।', 'info');
      });
    });

    body.querySelectorAll('[data-buy-qty-dec]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        store.updateBuyQty(Number(btn.getAttribute('data-buy-qty-dec')), -1);
      });
    });

    body.querySelectorAll('[data-buy-qty-inc]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        store.updateBuyQty(Number(btn.getAttribute('data-buy-qty-inc')), 1);
      });
    });
  }

  function initCart() {
    renderCart();
  }

  global.SphotikCart = {
    render: renderCart
  };

  if (typeof document !== 'undefined') {
    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', initCart);
    } else {
      initCart();
    }
  }
})(typeof window !== 'undefined' ? window : globalThis);
