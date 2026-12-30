/* ==========================================================================
   SPHOTIK (স্ফটিক) — Django Server-Backed Unified Cart Offcanvas Controller
   Hydrates #cartOffcanvasBody & #cartOffcanvasFooter from /api/cart/ and
   binds [data-borrow-book-id] / [data-buy-book-id] actions across all pages.
   ========================================================================== */

(function (global) {
  'use strict';

  function getCookie(name) {
    var m = document.cookie.match(new RegExp('(^|;\\s*)' + name + '=([^;]*)'));
    return m ? decodeURIComponent(m[2]) : '';
  }

  function esc(str) {
    return String(str === null || str === undefined ? '' : str)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;')
      .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  function postJson(url, payload) {
    return fetch(url, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRFToken': getCookie('csrftoken'),
        'X-Requested-With': 'XMLHttpRequest'
      },
      body: JSON.stringify(payload || {})
    }).then(function (r) {
      return r.json().then(function (data) {
        return { status: r.status, data: data };
      });
    });
  }

  function renderMiniCover(item) {
    if (item.cover_url) {
      return '<img src="' + esc(item.cover_url) + '" alt="' + esc(item.title_bn) + '" style="width:100%;height:100%;object-fit:cover;display:block;">';
    }
    return (
      '<div class="book-cover-art book-cover-art-sm ' + esc(item.cover_palette || 'cover-forest') + '" style="padding: 4px 3px 4px 5px;">' +
      '<div style="font-family: var(--font-serif-bn); font-size: 7px; line-height: 1.25; font-weight: 600; overflow: hidden; display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; position: relative; z-index: 1;">' +
      esc(item.title_bn) +
      '</div>' +
      '</div>'
    );
  }

  function updateBadges(cart) {
    document.querySelectorAll('[data-cart-badge]').forEach(function (badge) {
      if (cart.total_count > 0) {
        badge.textContent = cart.total_count_bn;
        badge.classList.remove('d-none');
      } else {
        badge.textContent = '0';
        badge.classList.add('d-none');
      }
    });

    var countBn = cart.total_count_bn || '0';
    var hasBuy = (cart.buy_items || []).length > 0;
    var dockTotal = hasBuy ? (cart.buy_subtotal_bn || '৳0') : '৳0';
    document.querySelectorAll('[data-cart-dock-count]').forEach(function (el) {
      el.textContent = countBn + ' টি';
    });
    document.querySelectorAll('[data-cart-dock-total]').forEach(function (el) {
      el.textContent = dockTotal;
    });
  }

  function syncCartButtons(cart) {
    var borrowIds = {};
    (cart.borrow_items || []).forEach(function (item) {
      borrowIds[String(item.book_id)] = true;
    });

    document.querySelectorAll('[data-borrow-book-id]').forEach(function (btn) {
      if (!btn.dataset.defaultHtml) {
        btn.dataset.defaultHtml = btn.innerHTML;
        btn.dataset.defaultOutline = btn.classList.contains('btn-sphotik-outline') ? '1' : '0';
      }
      var bid = String(btn.getAttribute('data-borrow-book-id'));
      if (borrowIds[bid]) {
        btn.dataset.inBorrowCart = '1';
        btn.classList.remove('btn-sphotik-outline');
        btn.classList.add('btn-sphotik');
        btn.innerHTML = '<i class="bi bi-check2" aria-hidden="true"></i> ব্যাগে যোগ হয়েছে';
      } else {
        btn.dataset.inBorrowCart = '0';
        if (btn.dataset.defaultOutline === '1') {
          btn.classList.remove('btn-sphotik');
          btn.classList.add('btn-sphotik-outline');
        }
        btn.innerHTML = btn.dataset.defaultHtml;
      }
    });

    var buyMap = {};
    (cart.buy_items || []).forEach(function (item) {
      buyMap[String(item.book_id)] = item;
    });

    document.querySelectorAll('[data-buy-book-id]').forEach(function (btn) {
      if (!btn.dataset.defaultHtml) {
        btn.dataset.defaultHtml = btn.innerHTML;
        btn.dataset.defaultOutline = btn.classList.contains('btn-sphotik-outline') ? '1' : '0';
      }
      var bid = String(btn.getAttribute('data-buy-book-id'));
      var buyItem = buyMap[bid];
      if (buyItem) {
        btn.dataset.inBuyCart = '1';
        btn.classList.remove('btn-sphotik-outline');
        btn.classList.add('btn-sphotik');
        var qtyNote = buyItem.quantity > 1 ? ' (' + esc(buyItem.quantity_bn) + ' টি)' : '';
        btn.innerHTML = '<i class="bi bi-check2" aria-hidden="true"></i> কার্টে যোগ হয়েছে' + qtyNote;
      } else {
        btn.dataset.inBuyCart = '0';
        if (btn.dataset.defaultOutline === '1') {
          btn.classList.remove('btn-sphotik');
          btn.classList.add('btn-sphotik-outline');
        }
        btn.innerHTML = btn.dataset.defaultHtml;
      }
    });
  }

  function renderCart(cart) {
    updateBadges(cart);
    syncCartButtons(cart);
    var body = document.getElementById('cartOffcanvasBody');
    var footer = document.getElementById('cartOffcanvasFooter');
    if (!body || !footer) return;

    var borrowItems = cart.borrow_items || [];
    var buyItems = cart.buy_items || [];

    if (borrowItems.length === 0 && buyItems.length === 0) {
      var emptySub = cart.book_purchase_enabled === false
        ? 'লাইব্রেরি থেকে পছন্দের ধারের বই বাছাই করুন।'
        : 'লাইব্রেরি থেকে ধারের বই বাছাই করুন; চাইলে সাথে ডিসকাউন্টে নতুন কপিও যোগ করতে পারবেন।';
      body.innerHTML =
        '<div class="text-center py-5 px-3">' +
        '<i class="bi bi-bag text-muted-ink fs-2 d-block mb-2" aria-hidden="true"></i>' +
        '<p class="fw-medium mb-1">আপনার বইয়ের ব্যাগ খালি</p>' +
        '<p class="small text-muted-ink mb-4">' + emptySub + '</p>' +
        '<a href="/catalog/" class="btn btn-sphotik-outline btn-sm btn-pill">লাইব্রেরি ঘুরে দেখুন</a>' +
        '</div>';
      footer.innerHTML = '<a href="/catalog/" class="btn btn-sphotik w-100 btn-pill">বই বাছাই করুন</a>';
      return;
    }

    var html = '';

    // Active member limit progress bars
    if (cart.is_active_member && cart.metrics) {
      var m = cart.metrics;
      var bookPct = m.max_books > 0 ? Math.min(100, Math.round((m.combined_count / m.max_books) * 100)) : 0;
      var valPct = m.limit_bdt > 0 ? Math.min(100, Math.round((m.combined_mrp / m.limit_bdt) * 100)) : 0;
      html +=
        '<div class="p-3 bg-paper border rounded mb-3">' +
        '<div class="mb-2">' +
        '<div class="d-flex justify-content-between small mb-1">' +
        '<span class="text-muted-ink">বইয়ের সংখ্যা</span>' +
        '<span class="fw-semibold text-ink">' + esc(m.combined_count_bn) + ' / ' + esc(m.max_books_bn) + ' টি</span>' +
        '</div>' +
        '<div class="progress sphotik-progress"><div class="progress-bar" style="width:' + bookPct + '%"></div></div>' +
        '</div>' +
        '<div>' +
        '<div class="d-flex justify-content-between small mb-1">' +
        '<span class="text-muted-ink">মূল্য সীমা</span>' +
        '<span class="fw-semibold text-ink">' + esc(m.combined_mrp_bn) + ' / ' + esc(m.limit_bdt_bn) + '</span>' +
        '</div>' +
        '<div class="progress sphotik-progress"><div class="progress-bar" style="width:' + valPct + '%"></div></div>' +
        '</div>' +
        '</div>';
    }

    // Section 1: Borrow List (shown for active members or when borrow items exist)
    if (cart.is_active_member || borrowItems.length > 0) {
      html +=
        '<div class="mb-4">' +
          '<div class="d-flex justify-content-between align-items-center mb-2">' +
            '<h3 class="h6 mb-0">ধারের বই</h3>' +
            '<span class="small text-muted-ink">30 দিন মেয়াদ</span>' +
          '</div>';

      if (borrowItems.length === 0) {
        html += '<div class="small text-muted-ink py-2 border-top border-bottom">এখনো কোনো ধারের বই যোগ করা হয়নি। <a href="/catalog/" class="text-brand fw-medium">বই যোগ করুন</a></div>';
      } else {
        html += '<div class="border-top border-bottom">' + borrowItems.map(function (b) {
          return (
            '<div class="cart-item-row">' +
              '<div class="cart-thumb">' + renderMiniCover(b) + '</div>' +
              '<div class="flex-grow-1 min-w-0">' +
                '<a href="' + esc(b.url) + '" class="small fw-semibold text-ink d-block text-truncate">' + esc(b.title_bn) + '</a>' +
                '<div class="small text-muted-ink text-truncate">' + esc(b.author_bn) + '</div>' +
                '<div class="small text-muted-ink mt-1">বইয়ের মূল্য: <strong class="text-ink">' + esc(b.mrp_bn) + '</strong></div>' +
              '</div>' +
              '<button type="button" class="cart-remove-btn" data-cart-remove-borrow="' + b.book_id + '" aria-label="সরান">' +
                '<i class="bi bi-trash3" aria-hidden="true"></i>' +
              '</button>' +
            '</div>'
          );
        }).join('') + '</div>';
      }
      html += '</div>';
    }

    // Section 2: Buy New List
    if (buyItems.length > 0) {
      var buyBadgeHtml = borrowItems.length > 0
        ? '<span class="sphotik-badge badge-sage" style="font-size: 0.7rem;">অতিরিক্ত ডেলিভারি চার্জ ৳0</span>'
        : '<span class="sphotik-badge badge-neutral" style="font-size: 0.7rem;">ওয়ান-ওয়ে ডেলিভারি</span>';
      html +=
        '<div class="mb-3">' +
          '<div class="d-flex justify-content-between align-items-center mb-2">' +
            '<h3 class="h6 mb-0">নতুন কপি ক্রয়</h3>' +
            buyBadgeHtml +
          '</div>' +
          '<div class="border-top border-bottom">' + buyItems.map(function (item) {
            return (
              '<div class="cart-item-row">' +
                '<div class="cart-thumb">' + renderMiniCover(item) + '</div>' +
                '<div class="flex-grow-1 min-w-0">' +
                  '<a href="' + esc(item.url) + '" class="small fw-semibold text-ink d-block text-truncate">' + esc(item.title_bn) + '</a>' +
                  '<div class="small text-muted-ink text-truncate">' + esc(item.author_bn || '') + '</div>' +
                  '<div class="small mt-1">' +
                    '<span class="fw-semibold text-brand">' + esc(item.sale_price_bn) + '</span> ' +
                    '<span class="text-muted-ink text-decoration-line-through" style="font-size: 0.78rem;">' + esc(item.mrp_bn) + '</span>' +
                  '</div>' +
                  '<div class="mt-2 d-flex align-items-center gap-2">' +
                    '<div class="qty-stepper">' +
                      '<button type="button" data-cart-buy-delta="-1" data-book-id="' + item.book_id + '" aria-label="সংখ্যা কমান">−</button>' +
                      '<span>' + esc(item.quantity_bn) + '</span>' +
                      '<button type="button" data-cart-buy-delta="1" data-book-id="' + item.book_id + '" aria-label="সংখ্যা বাড়ান">+</button>' +
                    '</div>' +
                    '<span class="small text-muted-ink">= ' + esc(item.subtotal_bn) + '</span>' +
                  '</div>' +
                '</div>' +
                '<button type="button" class="cart-remove-btn" data-cart-remove-buy="' + item.book_id + '" aria-label="সরান">' +
                  '<i class="bi bi-trash3" aria-hidden="true"></i>' +
                '</button>' +
              '</div>'
            );
          }).join('') + '</div>' +
          (borrowItems.length === 0 && cart.is_active_member
            ? '<div class="small text-muted-ink mt-2">টিপস: সাথে কোনো ধারের বই যোগ করলে নতুন বইয়ের ডেলিভারি চার্জ ৳0 হয়ে যাবে।</div>'
            : '') +
        '</div>';
    }

    body.innerHTML = html;

    var totalLabelValue = buyItems.length > 0 ? cart.buy_subtotal_bn : '৳0';
    var footerSummaryHtml =
      '<div class="small mb-3">' +
        (borrowItems.length > 0
          ? '<div class="d-flex justify-content-between text-muted-ink mb-1"><span>ধারের বই</span><span class="text-brand fw-medium">৳0</span></div>'
          : '') +
        (buyItems.length > 0
          ? '<div class="d-flex justify-content-between text-muted-ink mb-1"><span>নতুন বইয়ের মূল্য</span><span class="text-ink fw-medium">' + esc(cart.buy_subtotal_bn) + '</span></div>'
          : '') +
        '<div class="d-flex justify-content-between align-items-center pt-2 mt-2 border-top">' +
          '<span class="fw-semibold text-ink">Total</span>' +
          '<span class="fw-semibold text-ink">' + esc(totalLabelValue) + '</span>' +
        '</div>' +
      '</div>';

    footer.innerHTML =
      footerSummaryHtml +
      (cart.can_checkout
        ? '<a href="/checkout/" class="btn btn-sphotik w-100 btn-pill">' +
            (cart.authenticated ? 'চেকআউটে যান' : 'লগইন করে চেকআউট করুন') +
            ' <i class="bi bi-arrow-right-short" aria-hidden="true"></i></a>'
        : '<a href="/membership/" class="btn btn-sphotik-outline w-100 btn-pill">চেকআউট করতে সদস্য হোন</a>');
  }

  function refreshCart() {
    return fetch('/api/cart/', { headers: { 'X-Requested-With': 'XMLHttpRequest' } })
      .then(function (r) { return r.json(); })
      .then(function (res) {
        if (res && res.cart) renderCart(res.cart);
      })
      .catch(function () { });
  }

  function handleActionResponse(res, successType) {
    if (res.data && res.data.cart) renderCart(res.data.cart);
    if (res.data && res.data.message_bn && global.showToast) {
      global.showToast(res.data.message_bn, res.data.ok ? (successType || 'success') : 'warning');
    }
  }

  function initCartController() {
    refreshCart();

    var offcanvasEl = document.getElementById('sphotikCartOffcanvas');
    if (offcanvasEl) {
      offcanvasEl.addEventListener('show.bs.offcanvas', refreshCart);
    }

    document.addEventListener('click', function (e) {
      var borrowBtn = e.target.closest('[data-borrow-book-id]');
      if (borrowBtn) {
        e.preventDefault();
        if (borrowBtn.dataset.inBorrowCart === '1') {
          var oc = document.getElementById('sphotikCartOffcanvas');
          if (oc && global.bootstrap && global.bootstrap.Offcanvas) {
            global.bootstrap.Offcanvas.getOrCreateInstance(oc).show();
          }
          return;
        }
        var bid = Number(borrowBtn.getAttribute('data-borrow-book-id'));
        borrowBtn.disabled = true;
        postJson('/api/cart/borrow/add/', { book_id: bid })
          .then(function (res) {
            borrowBtn.disabled = false;
            handleActionResponse(res, 'success');
          })
          .catch(function () {
            borrowBtn.disabled = false;
          });
        return;
      }

      var buyBtn = e.target.closest('[data-buy-book-id]');
      if (buyBtn) {
        e.preventDefault();
        if (buyBtn.dataset.inBuyCart === '1') {
          var buyOc = document.getElementById('sphotikCartOffcanvas');
          if (buyOc && global.bootstrap && global.bootstrap.Offcanvas) {
            global.bootstrap.Offcanvas.getOrCreateInstance(buyOc).show();
          }
          return;
        }
        var buyId = Number(buyBtn.getAttribute('data-buy-book-id'));
        buyBtn.disabled = true;
        postJson('/api/cart/buy/add/', { book_id: buyId, quantity: 1 })
          .then(function (res) {
            buyBtn.disabled = false;
            handleActionResponse(res, 'success');
          })
          .catch(function () {
            buyBtn.disabled = false;
          });
        return;
      }

      var rmBorrow = e.target.closest('[data-cart-remove-borrow]');
      if (rmBorrow) {
        postJson('/api/cart/borrow/remove/', { book_id: Number(rmBorrow.getAttribute('data-cart-remove-borrow')) })
          .then(function (res) { handleActionResponse(res, 'info'); });
        return;
      }

      var rmBuy = e.target.closest('[data-cart-remove-buy]');
      if (rmBuy) {
        postJson('/api/cart/buy/remove/', { book_id: Number(rmBuy.getAttribute('data-cart-remove-buy')) })
          .then(function (res) { handleActionResponse(res, 'info'); });
        return;
      }

      var qtyBtn = e.target.closest('[data-cart-buy-delta]');
      if (qtyBtn) {
        postJson('/api/cart/buy/update/', {
          book_id: Number(qtyBtn.getAttribute('data-book-id')),
          delta: Number(qtyBtn.getAttribute('data-cart-buy-delta'))
        }).then(function (res) {
          if (res.data && res.data.cart) renderCart(res.data.cart);
        });
      }
    });
  }

  global.SphotikCart = { refresh: refreshCart };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initCartController);
  } else {
    initCartController();
  }
})(window);
