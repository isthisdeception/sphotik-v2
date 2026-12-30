/* ==========================================================================
   SPHOTIK (স্ফটিক) — Member Profile & 5-Step Borrow-to-Return Journey
   Renders identity/membership overview, active loan 5-step stepper with
   return-pickup & renewal modals, history, saved books, addresses & info.
   ========================================================================== */

(function () {
  'use strict';

  const LOAN_STEPS = [
    { index: 1, label: 'অর্ডার গৃহীত' },
    { index: 2, label: 'পথে আছে' },
    { index: 3, label: 'আপনার হাতে' },
    { index: 4, label: 'ফেরত পিকআপ' },
    { index: 5, label: 'সম্পন্ন' }
  ];

  const uiState = {
    activeTab: 'history', // 'history' | 'saved' | 'account'
    showAddAddressForm: false
  };

  function initProfilePage() {
    const data = window.SphotikData;
    const store = window.SphotikStore;
    const layout = window.SphotikLayout;
    if (!data || !store || !layout) return;

    bindTabs();
    bindModals(store, layout);
    renderProfile(data, store, layout);

    store.subscribe(function () {
      renderProfile(data, store, layout);
    });

    document.addEventListener('sphotik:persona-change', function () {
      renderProfile(data, store, layout);
    });
  }

  function bindTabs() {
    const btns = document.querySelectorAll('[data-profile-tab]');
    btns.forEach(function (btn) {
      btn.addEventListener('click', function () {
        uiState.activeTab = btn.getAttribute('data-profile-tab');
        syncTabVisibility();
      });
    });
  }

  function syncTabVisibility() {
    document.querySelectorAll('[data-profile-tab]').forEach(function (btn) {
      const isActive = btn.getAttribute('data-profile-tab') === uiState.activeTab;
      btn.classList.toggle('active', isActive);
      btn.setAttribute('aria-selected', isActive ? 'true' : 'false');
    });

    const hist = document.getElementById('profileTabHistory');
    const saved = document.getElementById('profileTabSaved');
    const acct = document.getElementById('profileTabAccount');

    if (hist) hist.classList.toggle('d-none', uiState.activeTab !== 'history');
    if (saved) saved.classList.toggle('d-none', uiState.activeTab !== 'saved');
    if (acct) acct.classList.toggle('d-none', uiState.activeTab !== 'account');
  }

  function renderProfile(data, store, layout) {
    const guestEl = document.getElementById('profileGuestPrompt');
    const mainEl = document.getElementById('profileMainContent');
    if (!guestEl || !mainEl) return;

    if (store.isGuest()) {
      guestEl.classList.remove('d-none');
      mainEl.classList.add('d-none');
      return;
    }

    guestEl.classList.add('d-none');
    mainEl.classList.remove('d-none');

    renderOverviewCard(store, layout);
    renderActiveLoanCard(data, store, layout);
    renderHistoryTab(store, layout);
    renderSavedTab(data, store, layout);
    renderAccountTab(data, store, layout);
    syncTabVisibility();
  }

  /* ------------------------------------------------------------------------
     1. Member Identity & Membership Overview Card
     ------------------------------------------------------------------------ */
  function renderOverviewCard(store, layout) {
    const container = document.getElementById('profileOverviewSection');
    if (!container) return;

    const user = store.getCurrentUser();
    const isActive = store.isActiveMember();
    const m = user.membership;

    const statusBadge = isActive
      ? '<span class="sphotik-badge badge-sage"><i class="bi bi-check2-circle" aria-hidden="true"></i> সক্রিয় সদস্য</span>'
      : '<span class="sphotik-badge badge-amber"><i class="bi bi-clock" aria-hidden="true"></i> যাচাইকরণ অপেক্ষমাণ</span>';

    const pathText = m ? m.path_bn : 'এখনো আবেদন করা হয়নি';
    const validityText = m
      ? (isActive
          ? 'শুরু: ' + m.start_date_bn + ' · শেষ: ' + m.end_date_bn + ' (3 বছর)'
          : 'যাচাইয়ের পর 3 বছর মেয়াদ শুরু হবে')
      : '—';
    const limitText = m
      ? store.formatBDT(user.borrowLimitBDT) + ' পর্যন্ত · সর্বোচ্চ ' + store.toBnDigits(user.maxBorrowBooks) + ' টি বই'
      : '—';

    container.innerHTML =
      '<div class="sphotik-card overflow-hidden">' +
        '<!-- Identity Header -->' +
        '<div class="p-4 border-bottom">' +
          '<div class="d-flex flex-column flex-md-row align-items-md-center justify-content-between gap-3">' +
            '<div>' +
              '<div class="d-flex align-items-center flex-wrap gap-2 mb-1">' +
                '<h1 class="h3 mb-0">' + layout.escapeHtml(user.name_bn || 'পাঠক') + '</h1>' +
                statusBadge +
              '</div>' +
              '<div class="small text-muted-ink d-flex flex-wrap gap-3">' +
                (user.phone ? '<span><i class="bi bi-telephone me-1" aria-hidden="true"></i>' + layout.escapeHtml(user.phone) + '</span>' : '') +
                (user.email ? '<span><i class="bi bi-envelope me-1" aria-hidden="true"></i>' + layout.escapeHtml(user.email) + '</span>' : '') +
                (user.district_bn ? '<span><i class="bi bi-geo-alt me-1" aria-hidden="true"></i>' + layout.escapeHtml(user.district_bn) + '</span>' : '') +
              '</div>' +
            '</div>' +
            '<div>' +
              '<button type="button" id="profileLogoutBtn" class="btn btn-ghost btn-sm">' +
                '<i class="bi bi-box-arrow-right" aria-hidden="true"></i> লগআউট' +
              '</button>' +
            '</div>' +
          '</div>' +
        '</div>' +

        '<!-- Membership Metadata Strip -->' +
        '<div class="row g-0 border-bottom bg-paper">' +
          '<div class="col-md-4 profile-metric-cell">' +
            '<div class="small text-muted-ink">সদস্যপদের ধরন</div>' +
            '<div class="fw-semibold small text-ink">' + layout.escapeHtml(pathText) + '</div>' +
          '</div>' +
          '<div class="col-md-4 profile-metric-cell">' +
            '<div class="small text-muted-ink">মেয়াদ</div>' +
            '<div class="fw-semibold small text-ink">' + layout.escapeHtml(validityText) + '</div>' +
          '</div>' +
          '<div class="col-md-4 profile-metric-cell">' +
            '<div class="small text-muted-ink">ধার নেওয়ার সীমা</div>' +
            '<div class="fw-semibold small text-ink">' + layout.escapeHtml(limitText) + '</div>' +
          '</div>' +
        '</div>' +

        '<!-- 3 Clean Metric Boxes -->' +
        '<div class="row g-0">' +
          '<div class="col-md-4 profile-metric-cell">' +
            '<div class="small text-muted-ink mb-1">আজ পর্যন্ত মোট ধার নেওয়া বই</div>' +
            '<div class="h3 mb-0 text-ink">' + store.toBnDigits(user.stats.lifetime_borrowed) + ' টি</div>' +
          '</div>' +
          '<div class="col-md-4 profile-metric-cell">' +
            '<div class="small text-muted-ink mb-1">বর্তমানে আপনার কাছে আছে</div>' +
            '<div class="h3 mb-0 text-brand">' + store.toBnDigits(user.stats.currently_held) + ' টি</div>' +
          '</div>' +
          '<div class="col-md-4 profile-metric-cell">' +
            '<div class="small text-muted-ink mb-1">মোট কেনা নতুন বই</div>' +
            '<div class="h3 mb-0 text-ink">' + store.toBnDigits(user.stats.total_purchased_new) + ' টি</div>' +
          '</div>' +
        '</div>' +
      '</div>';

    const logoutBtn = document.getElementById('profileLogoutBtn');
    if (logoutBtn) {
      logoutBtn.addEventListener('click', function () {
        store.setPersona('guest');
        layout.showToast('সফলভাবে লগআউট সম্পন্ন হয়েছে।', 'info');
      });
    }
  }

  /* ------------------------------------------------------------------------
     2. Active Loan — Simple 5-Step Journey Card
     ------------------------------------------------------------------------ */
  function renderActiveLoanCard(data, store, layout) {
    const container = document.getElementById('profileActiveLoanSection');
    if (!container) return;

    const state = store.getState();

    // Pending Member view
    if (store.isPending()) {
      const app = state.membershipApplication;
      container.innerHTML =
        '<div class="sphotik-card p-4">' +
          '<div class="d-flex flex-column flex-md-row align-items-md-center justify-content-between gap-3">' +
            '<div>' +
              '<span class="sphotik-badge badge-amber mb-2"><i class="bi bi-clock" aria-hidden="true"></i> অ্যাডমিন যাচাইকরণ অপেক্ষমাণ</span>' +
              '<h2 class="h5 mb-1">' +
                (app ? 'আপনার সদস্যপদের আবেদনটি পর্যালোচনাধীন রয়েছে' : 'আপনার সদস্যপদ এখনো সম্পূর্ণ হয়নি') +
              '</h2>' +
              '<p class="small text-muted-ink mb-0">' +
                (app
                  ? 'আবেদন নম্বর: ' + layout.escapeHtml(app.id || '—') + ' · মাধ্যম: ' + layout.escapeHtml(app.path_bn || '—') + '। অ্যাডমিন অনুমোদনের পর থেকেই আপনি বই ধার নিতে পারবেন।'
                  : 'বই প্রদান অথবা লাইব্রেরি উন্নয়ন তহবিলে অবদান রেখে সদস্যপদের আবেদন জমা দিন।') +
              '</p>' +
            '</div>' +
            '<a href="membership.html" class="btn btn-sphotik-outline btn-sm flex-shrink-0">' +
              (app ? 'আবেদনের বিবরণ দেখুন' : 'আবেদন সম্পন্ন করুন') +
            '</a>' +
          '</div>' +
        '</div>';
      return;
    }

    const loan = state.activeLoan;
    if (!loan || !loan.books || loan.books.length === 0) {
      container.innerHTML =
        '<div class="sphotik-card p-4 p-md-5 text-center">' +
          '<i class="bi bi-book fs-2 text-muted-ink d-block mb-2" aria-hidden="true"></i>' +
          '<h2 class="h5 mb-1">এই মুহূর্তে আপনার কাছে কোনো ধারের বই নেই</h2>' +
          '<p class="small text-muted-ink mb-3">লাইব্রেরি থেকে আপনার সীমার মধ্যে একসাথে সর্বোচ্চ 5 টি বই ধার নিতে পারবেন।</p>' +
          '<a href="catalog.html" class="btn btn-sphotik btn-sm btn-pill">লাইব্রেরি ঘুরে দেখুন</a>' +
        '</div>';
      return;
    }

    const stepHtml = LOAN_STEPS.map(function (st) {
      const isDone = st.index < loan.step_index;
      const isCurrent = st.index === loan.step_index;
      const cls = isDone ? 'is-done' : (isCurrent ? 'is-current' : '');
      const dotContent = isDone
        ? '<i class="bi bi-check2" aria-hidden="true"></i>'
        : store.toBnDigits(st.index);

      return (
        '<div class="loan-step ' + cls + '">' +
          '<span class="loan-step-dot">' + dotContent + '</span>' +
          '<span>' + layout.escapeHtml(st.label) + '</span>' +
        '</div>'
      );
    }).join('');

    const heldBooksHtml = loan.books.map(function (b) {
      const fullBook = data.BOOKS.find(function (item) { return item.id === b.book_id; }) || b;
      const canBuy = fullBook.can_buy_new !== false && fullBook.sale_price;
      return (
        '<div class="held-book-row flex-wrap">' +
          '<div class="d-flex align-items-center gap-3 min-w-0">' +
            '<div class="cart-thumb">' + layout.renderBookCover(fullBook, { size: 'xs' }) + '</div>' +
            '<div class="min-w-0">' +
              '<a href="book.html?id=' + encodeURIComponent(b.book_id) + '" class="fw-semibold text-ink d-block">' +
                layout.escapeHtml(b.title_bn) +
              '</a>' +
              '<div class="small text-muted-ink">' +
                layout.escapeHtml(b.author_bn) + ' · মূল দাম ' + store.formatBDT(b.mrp) +
              '</div>' +
            '</div>' +
          '</div>' +
          (canBuy
            ? '<button type="button" class="btn btn-sphotik-outline btn-sm" data-loan-buy-new="' + b.book_id + '">' +
                'নতুন কপি কিনুন (' + store.formatBDT(fullBook.sale_price) + ')' +
              '</button>'
            : '') +
        '</div>'
      );
    }).join('');

    const returnBanner = loan.return_requested
      ? '<div class="sphotik-notice small mb-3">' +
          '<i class="bi bi-check2-circle me-1" aria-hidden="true"></i>' +
          '<strong>ফেরত পিকআপ অনুরোধ গৃহীত (কুরিয়ার নির্ধারণ অপেক্ষমাণ)</strong>' +
          (loan.return_pickup_info && loan.return_pickup_info.date
            ? ' · তারিখ: ' + layout.escapeHtml(store.toBnDigits(loan.return_pickup_info.date)) +
              ' (' + layout.escapeHtml(loan.return_pickup_info.slot || '') + ')'
            : '') +
        '</div>'
      : '';

    const renewBanner = loan.renewal_requested
      ? '<div class="sphotik-notice-amber small mb-3">' +
          '<i class="bi bi-clock-history me-1" aria-hidden="true"></i>' +
          '<strong>সময় বাড়ানোর অনুরোধ (রিনিউ) গৃহীত হয়েছে</strong> — লাইব্রেরি থেকে শীঘ্রই নতুন তারিখ জানিয়ে দেওয়া হবে।' +
        '</div>'
      : '';

    container.innerHTML =
      '<div class="sphotik-card p-4">' +
        '<div class="d-flex flex-column flex-md-row align-items-md-start justify-content-between gap-2 pb-3 mb-4 border-bottom">' +
          '<div>' +
            '<p class="eyebrow-label mb-1">বর্তমানে ধার নেওয়া বই · ' + layout.escapeHtml(loan.order_id) + '</p>' +
            '<h2 class="h4 mb-1">' + layout.escapeHtml(loan.status_bn) + '</h2>' +
            '<div class="small text-muted-ink">' + layout.escapeHtml(loan.courier_bn || '') + '</div>' +
          '</div>' +
          '<div class="text-md-end">' +
            '<span class="sphotik-badge badge-amber">' +
              '<i class="bi bi-calendar-event" aria-hidden="true"></i>' +
              'জমা দেওয়ার শেষ তারিখ: ' + layout.escapeHtml(loan.due_date_bn) +
              ' · ' + store.toBnDigits(loan.days_left) + ' দিন বাকি' +
            '</span>' +
          '</div>' +
        '</div>' +

        '<!-- 5-Step Horizontal Progress Stepper -->' +
        '<div class="loan-stepper loan-stepper-track mb-4 pb-2">' + stepHtml + '</div>' +

        returnBanner +
        renewBanner +

        '<!-- Currently Held Books List -->' +
        '<div class="border-top border-bottom mb-4">' + heldBooksHtml + '</div>' +

        '<!-- Clear Action Bar -->' +
        '<div class="d-flex flex-wrap align-items-center justify-content-between gap-2">' +
          '<div class="d-flex flex-wrap gap-2">' +
            (loan.return_requested
              ? '<button type="button" class="btn btn-sphotik btn-pill" disabled><i class="bi bi-check2" aria-hidden="true"></i> ফেরত পিকআপ অনুরোধ গৃহীত</button>'
              : '<button type="button" id="openReturnModalBtn" class="btn btn-sphotik btn-pill">' +
                  '<i class="bi bi-box-arrow-in-left" aria-hidden="true"></i> বই ফেরত দেওয়ার অনুরোধ করুন' +
                '</button>') +
            (loan.renewal_requested
              ? '<button type="button" class="btn btn-sphotik-outline btn-pill" disabled>রিনিউ অনুরোধ পাঠানো হয়েছে</button>'
              : '<button type="button" id="openRenewModalBtn" class="btn btn-sphotik-outline btn-pill">' +
                  '<i class="bi bi-arrow-repeat" aria-hidden="true"></i> সময় বাড়ানোর অনুরোধ (রিনিউ)' +
                '</button>') +
          '</div>' +
          '<span class="small text-muted-ink">নতুন কপি নিলে ফেরত কুরিয়ার বা পরের অর্ডারে ৳0 ডেলিভারিতে পাবেন</span>' +
        '</div>' +
      '</div>';

    // Bind "Buy New Copy" on held books
    container.querySelectorAll('[data-loan-buy-new]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        const bookId = Number(btn.getAttribute('data-loan-buy-new'));
        const res = store.addToBuyCart(bookId, 1);
        layout.showToast(res.reason_bn, res.ok ? 'success' : 'warning');
      });
    });

    // Bind Return Pickup modal opener
    const returnBtn = document.getElementById('openReturnModalBtn');
    if (returnBtn) {
      returnBtn.addEventListener('click', function () {
        prepareReturnPickupModal(store);
        const modalEl = document.getElementById('returnPickupModal');
        if (modalEl && window.bootstrap && window.bootstrap.Modal) {
          window.bootstrap.Modal.getOrCreateInstance(modalEl).show();
        }
      });
    }

    // Bind Renew modal opener
    const renewBtn = document.getElementById('openRenewModalBtn');
    if (renewBtn) {
      renewBtn.addEventListener('click', function () {
        const modalEl = document.getElementById('renewLoanModal');
        if (modalEl && window.bootstrap && window.bootstrap.Modal) {
          window.bootstrap.Modal.getOrCreateInstance(modalEl).show();
        }
      });
    }
  }

  function prepareReturnPickupModal(store) {
    const dateInput = document.getElementById('pickupDateInput');
    const addrSelect = document.getElementById('pickupAddressSelect');

    if (dateInput && !dateInput.value) {
      const tomorrow = new Date(Date.now() + 86400000);
      dateInput.value = tomorrow.toISOString().split('T')[0];
    }

    if (addrSelect) {
      const addresses = store.getState().addresses || [];
      if (addresses.length === 0) {
        addrSelect.innerHTML = '<option value="প্রোফাইলের বর্তমান ঠিকানা">প্রোফাইলের বর্তমান ঠিকানা</option>';
      } else {
        addrSelect.innerHTML = addresses.map(function (a) {
          const text = (a.label_bn || a.district_bn) + ' — ' + a.address_line_bn + ', ' + a.area_bn;
          return '<option value="' + text.replace(/"/g, '&quot;') + '"' + (a.is_default ? ' selected' : '') + '>' + text + '</option>';
        }).join('');
      }
    }
  }

  function bindModals(store, layout) {
    const returnForm = document.getElementById('returnPickupForm');
    if (returnForm) {
      returnForm.addEventListener('submit', function (e) {
        e.preventDefault();
        const dateVal = document.getElementById('pickupDateInput').value;
        const slotVal = document.getElementById('pickupSlotSelect').value;
        const addrVal = document.getElementById('pickupAddressSelect').value;
        const noteVal = (document.getElementById('pickupNoteInput').value || '').trim();

        store.requestReturnPickup({
          date: dateVal,
          slot: slotVal,
          address: addrVal,
          note: noteVal
        });

        const modalEl = document.getElementById('returnPickupModal');
        if (modalEl && window.bootstrap && window.bootstrap.Modal) {
          window.bootstrap.Modal.getOrCreateInstance(modalEl).hide();
        }
        layout.showToast('ফেরত পিকআপ অনুরোধ গৃহীত হয়েছে — কুরিয়ার নির্ধারণ অপেক্ষমাণ।', 'success');
      });
    }

    const renewForm = document.getElementById('renewLoanForm');
    if (renewForm) {
      renewForm.addEventListener('submit', function (e) {
        e.preventDefault();
        const daysVal = document.getElementById('renewDaysSelect').value;
        const noteVal = (document.getElementById('renewNoteInput').value || '').trim();

        store.requestLoanRenewal({
          days: daysVal,
          note: noteVal
        });

        const modalEl = document.getElementById('renewLoanModal');
        if (modalEl && window.bootstrap && window.bootstrap.Modal) {
          window.bootstrap.Modal.getOrCreateInstance(modalEl).hide();
        }
        layout.showToast('সময় বাড়ানোর অনুরোধ (' + daysVal + ') লাইব্রেরিতে পাঠানো হয়েছে।', 'success');
      });
    }
  }

  /* ------------------------------------------------------------------------
     3A. History Tab (Past Borrowed Books + Purchased New Copies)
     ------------------------------------------------------------------------ */
  function renderHistoryTab(store, layout) {
    const container = document.getElementById('profileTabHistory');
    if (!container) return;

    const state = store.getState();
    const loans = state.loanHistory || [];
    const purchases = state.purchasedHistory || [];

    const loanRows = loans.length > 0
      ? '<div class="table-responsive">' +
          '<table class="table sphotik-table">' +
            '<thead><tr><th>তারিখ</th><th>বইয়ের নাম</th><th>ফেরতের তারিখ</th><th class="text-end">অবস্থা</th></tr></thead>' +
            '<tbody>' +
              loans.map(function (item) {
                return (
                  '<tr>' +
                    '<td class="small text-muted-ink text-nowrap">' + layout.escapeHtml(item.borrowed_date_bn) + '</td>' +
                    '<td>' +
                      '<a href="book.html?id=' + encodeURIComponent(item.book_id) + '" class="fw-medium text-ink d-block">' +
                        layout.escapeHtml(item.title_bn) +
                      '</a>' +
                      '<span class="small text-muted-ink">' + layout.escapeHtml(item.author_bn) + '</span>' +
                    '</td>' +
                    '<td class="small text-muted-ink text-nowrap">' + layout.escapeHtml(item.returned_date_bn) + '</td>' +
                    '<td class="text-end"><span class="sphotik-badge badge-sage">' + layout.escapeHtml(item.status_bn) + '</span></td>' +
                  '</tr>'
                );
              }).join('') +
            '</tbody>' +
          '</table>' +
        '</div>'
      : '<div class="p-4 text-center small text-muted-ink">এখনো কোনো পূর্ববর্তী ধারের ইতিহাস নেই।</div>';

    const purchaseRows = purchases.length > 0
      ? '<div class="table-responsive">' +
          '<table class="table sphotik-table">' +
            '<thead><tr><th>তারিখ</th><th>কেনা নতুন বই</th><th>ডেলিভারি</th><th class="text-end">পরিশোধিত</th></tr></thead>' +
            '<tbody>' +
              purchases.map(function (p) {
                return (
                  '<tr>' +
                    '<td class="small text-muted-ink text-nowrap">' + layout.escapeHtml(p.date_bn) + '</td>' +
                    '<td>' +
                      '<a href="book.html?id=' + encodeURIComponent(p.book_id) + '" class="fw-medium text-ink d-block">' +
                        layout.escapeHtml(p.title_bn) +
                      '</a>' +
                      '<span class="small text-muted-ink">' + layout.escapeHtml(p.author_bn) + '</span>' +
                    '</td>' +
                    '<td class="small text-brand">ফ্রি (৳0)</td>' +
                    '<td class="text-end fw-semibold">' + store.formatBDT(p.paid_bdt) + '</td>' +
                  '</tr>'
                );
              }).join('') +
            '</tbody>' +
          '</table>' +
        '</div>'
      : '<div class="p-4 text-center small text-muted-ink">এখনো কোনো নতুন কপি কেনা হয়নি।</div>';

    container.innerHTML =
      '<div class="d-flex flex-column gap-4">' +
        '<div class="sphotik-card overflow-hidden">' +
          '<div class="px-4 py-3 border-bottom d-flex justify-content-between align-items-center">' +
            '<h2 class="h6 mb-0">পূর্ববর্তী ধারের ইতিহাস</h2>' +
            '<span class="small text-muted-ink">' + store.toBnDigits(loans.length) + ' টি বই</span>' +
          '</div>' +
          loanRows +
        '</div>' +
        '<div class="sphotik-card overflow-hidden">' +
          '<div class="px-4 py-3 border-bottom d-flex justify-content-between align-items-center">' +
            '<h2 class="h6 mb-0">কেনা নতুন বইয়ের তালিকা</h2>' +
            '<span class="small text-muted-ink">' + store.toBnDigits(purchases.length) + ' টি বই</span>' +
          '</div>' +
          purchaseRows +
        '</div>' +
      '</div>';
  }

  /* ------------------------------------------------------------------------
     3B. Saved Books Tab
     ------------------------------------------------------------------------ */
  function renderSavedTab(data, store, layout) {
    const container = document.getElementById('profileTabSaved');
    if (!container) return;

    const savedIds = store.getState().savedBookIds || [];
    const books = savedIds
      .map(function (id) { return data.BOOKS.find(function (b) { return b.id === id; }); })
      .filter(Boolean);

    if (books.length === 0) {
      container.innerHTML =
        '<div class="sphotik-card p-5 text-center">' +
          '<i class="bi bi-bookmark fs-2 text-muted-ink d-block mb-2" aria-hidden="true"></i>' +
          '<p class="fw-medium mb-1">কোনো বই সংরক্ষিত নেই</p>' +
          '<p class="small text-muted-ink mb-3">পছন্দের বইগুলো পরে পড়ার জন্য সংরক্ষণ করে রাখুন।</p>' +
          '<a href="catalog.html" class="btn btn-sphotik-outline btn-sm btn-pill">লাইব্রেরি দেখুন</a>' +
        '</div>';
      return;
    }

    container.innerHTML =
      '<div class="row row-cols-2 row-cols-md-3 row-cols-lg-4 g-3">' +
        books.map(function (book) {
          return (
            '<div class="col">' +
              '<article class="book-card">' +
                '<a href="book.html?id=' + encodeURIComponent(book.id) + '" class="book-card-link">' +
                  '<div class="book-cover-frame mb-3">' + layout.renderBookCover(book, { size: 'md' }) + '</div>' +
                  '<h3 class="book-card-title">' + layout.escapeHtml(book.title_bn) + '</h3>' +
                  '<div class="book-card-author">' + layout.escapeHtml(book.author_bn) + '</div>' +
                '</a>' +
                '<div class="mt-auto pt-2 border-top d-flex justify-content-between align-items-center gap-2">' +
                  '<span class="small fw-semibold">' + store.formatBDT(book.mrp) + '</span>' +
                  '<button type="button" class="btn btn-link btn-sm p-0 text-muted-ink text-decoration-none small" data-unsave-book="' + book.id + '">' +
                    '<i class="bi bi-x-lg" aria-hidden="true"></i> সরান' +
                  '</button>' +
                '</div>' +
              '</article>' +
            '</div>'
          );
        }).join('') +
      '</div>';

    container.querySelectorAll('[data-unsave-book]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        store.toggleSavedBook(Number(btn.getAttribute('data-unsave-book')));
        layout.showToast('সংরক্ষিত তালিকা থেকে বইটি সরানো হয়েছে।', 'info');
      });
    });
  }

  /* ------------------------------------------------------------------------
     3C. Addresses (up to 3) & Profile Edit Tab
     ------------------------------------------------------------------------ */
  function renderAccountTab(data, store, layout) {
    const container = document.getElementById('profileTabAccount');
    if (!container) return;

    const state = store.getState();
    const user = store.getCurrentUser();
    const addresses = state.addresses || [];
    const canAddMore = addresses.length < 3;

    const districtOpts = data.BANGLADESH_DISTRICTS.map(function (d) {
      const sel = d === user.district_bn ? 'selected' : '';
      return '<option value="' + d + '" ' + sel + '>' + d + '</option>';
    }).join('');

    const addrCards = addresses.length > 0
      ? addresses.map(function (addr) {
          return (
            '<div class="p-3 border rounded bg-paper d-flex flex-column gap-1">' +
              '<div class="d-flex justify-content-between align-items-center gap-2">' +
                '<div class="d-flex align-items-center gap-2">' +
                  '<strong class="small text-ink">' + layout.escapeHtml(addr.label_bn || addr.district_bn) + '</strong>' +
                  (addr.is_default ? '<span class="sphotik-badge badge-sage" style="font-size: 0.68rem;">প্রধান ঠিকানা</span>' : '') +
                '</div>' +
                '<div class="d-flex align-items-center gap-2">' +
                  (!addr.is_default
                    ? '<button type="button" class="btn btn-link btn-sm p-0 text-brand text-decoration-none small" data-set-default-addr="' + layout.escapeHtml(addr.id) + '">প্রধান করুন</button>'
                    : '') +
                  '<button type="button" class="btn btn-link btn-sm p-0 text-muted-ink text-decoration-none small" data-del-addr="' + layout.escapeHtml(addr.id) + '">মুছুন</button>' +
                '</div>' +
              '</div>' +
              '<div class="small text-muted-ink">' +
                layout.escapeHtml(addr.address_line_bn) + ', ' + layout.escapeHtml(addr.area_bn) + ', ' + layout.escapeHtml(addr.district_bn) +
              '</div>' +
              '<div class="small text-muted-ink">ফোন: ' + layout.escapeHtml(addr.phone) + '</div>' +
            '</div>'
          );
        }).join('')
      : '<div class="small text-muted-ink">এখনো কোনো ডেলিভারি ঠিকানা সংরক্ষণ করা হয়নি।</div>';

    container.innerHTML =
      '<div class="row g-4 align-items-start">' +
        '<!-- Left: Saved Addresses (max 3) -->' +
        '<div class="col-lg-7">' +
          '<div class="sphotik-card p-4">' +
            '<div class="d-flex justify-content-between align-items-center flex-wrap gap-2 mb-3">' +
              '<div>' +
                '<h2 class="h6 mb-0">সংরক্ষিত ডেলিভারি ঠিকানা</h2>' +
                '<div class="small text-muted-ink">সর্বোচ্চ 3 টি ঠিকানা সংরক্ষণ করা যাবে (' + store.toBnDigits(addresses.length) + '/3)</div>' +
              '</div>' +
              (canAddMore
                ? '<button type="button" id="profileToggleAddrBtn" class="btn btn-sphotik-outline btn-sm">' +
                    (uiState.showAddAddressForm ? 'ফর্ম বন্ধ করুন' : '+ নতুন ঠিকানা') +
                  '</button>'
                : '') +
            '</div>' +

            '<div class="d-flex flex-column gap-2">' + addrCards + '</div>' +

            (canAddMore && uiState.showAddAddressForm
              ? '<form id="profileAddAddressForm" class="mt-3 pt-3 border-top" novalidate>' +
                  '<div class="row g-2">' +
                    '<div class="col-sm-6">' +
                      '<label class="form-label small" for="profAddrLabel">ঠিকানার নাম</label>' +
                      '<input id="profAddrLabel" type="text" class="form-control form-control-sm" placeholder="যেমন: বাসা বা অফিস" required>' +
                    '</div>' +
                    '<div class="col-sm-6">' +
                      '<label class="form-label small" for="profAddrDistrict">জেলা</label>' +
                      '<select id="profAddrDistrict" class="form-select form-select-sm">' + districtOpts + '</select>' +
                    '</div>' +
                    '<div class="col-sm-6">' +
                      '<label class="form-label small" for="profAddrArea">থানা / এলাকা</label>' +
                      '<input id="profAddrArea" type="text" class="form-control form-control-sm" placeholder="যেমন: উত্তরা, মিরপুর" required>' +
                    '</div>' +
                    '<div class="col-sm-6">' +
                      '<label class="form-label small" for="profAddrPhone">ফোন নম্বর</label>' +
                      '<input id="profAddrPhone" type="tel" class="form-control form-control-sm" value="' + layout.escapeHtml(user.phone || '') + '" required>' +
                    '</div>' +
                    '<div class="col-12">' +
                      '<label class="form-label small" for="profAddrLine">বিস্তারিত ঠিকানা</label>' +
                      '<input id="profAddrLine" type="text" class="form-control form-control-sm" placeholder="বাড়ি, রোড, ফ্ল্যাট নম্বর" required>' +
                    '</div>' +
                    '<div class="col-12 pt-1">' +
                      '<button type="submit" class="btn btn-sphotik btn-sm">ঠিকানা সংরক্ষণ করুন</button>' +
                    '</div>' +
                  '</div>' +
                '</form>'
              : '') +
          '</div>' +
        '</div>' +

        '<!-- Right: Profile Info Edit -->' +
        '<div class="col-lg-5">' +
          '<form id="profileEditForm" class="sphotik-card p-4" novalidate>' +
            '<h2 class="h6 mb-3">ব্যক্তিগত তথ্য হালনাগাদ</h2>' +
            '<div class="mb-3">' +
              '<label for="profEditName" class="form-label">পূর্ণ নাম</label>' +
              '<input id="profEditName" type="text" class="form-control" value="' + layout.escapeHtml(user.name_bn || '') + '" required>' +
            '</div>' +
            '<div class="mb-3">' +
              '<label for="profEditPhone" class="form-label">মোবাইল নম্বর</label>' +
              '<input id="profEditPhone" type="tel" class="form-control" value="' + layout.escapeHtml(user.phone || '') + '" required>' +
            '</div>' +
            '<div class="mb-3">' +
              '<label for="profEditDistrict" class="form-label">জেলা</label>' +
              '<select id="profEditDistrict" class="form-select">' + districtOpts + '</select>' +
            '</div>' +
            '<button type="submit" class="btn btn-sphotik btn-sm btn-pill px-4">তথ্য সংরক্ষণ করুন</button>' +
          '</form>' +
        '</div>' +
      '</div>';

    // Bind address & profile actions
    const toggleBtn = document.getElementById('profileToggleAddrBtn');
    if (toggleBtn) {
      toggleBtn.addEventListener('click', function () {
        uiState.showAddAddressForm = !uiState.showAddAddressForm;
        renderAccountTab(data, store, layout);
      });
    }

    container.querySelectorAll('[data-set-default-addr]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        store.setDefaultAddress(btn.getAttribute('data-set-default-addr'));
        layout.showToast('প্রধান ডেলিভারি ঠিকানা পরিবর্তন হয়েছে।', 'success');
      });
    });

    container.querySelectorAll('[data-del-addr]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        store.removeAddress(btn.getAttribute('data-del-addr'));
        layout.showToast('ঠিকানাটি মুছে ফেলা হয়েছে।', 'info');
      });
    });

    const addAddrForm = document.getElementById('profileAddAddressForm');
    if (addAddrForm) {
      addAddrForm.addEventListener('submit', function (e) {
        e.preventDefault();
        const label = (document.getElementById('profAddrLabel').value || '').trim();
        const district = document.getElementById('profAddrDistrict').value;
        const area = (document.getElementById('profAddrArea').value || '').trim();
        const phone = (document.getElementById('profAddrPhone').value || '').trim();
        const line = (document.getElementById('profAddrLine').value || '').trim();

        if (!label || !area || !phone || !line) {
          layout.showToast('অনুগ্রহ করে ঠিকানার সব ঘর পূরণ করুন।', 'warning');
          return;
        }

        const res = store.addAddress({
          label_bn: label,
          division_bn: district,
          district_bn: district,
          area_bn: area,
          address_line_bn: line,
          phone: phone
        });
        if (!res.ok) {
          layout.showToast(res.reason_bn, 'warning');
          return;
        }
        uiState.showAddAddressForm = false;
        layout.showToast('নতুন ঠিকানা সংরক্ষণ করা হয়েছে।', 'success');
      });
    }

    const editForm = document.getElementById('profileEditForm');
    if (editForm) {
      editForm.addEventListener('submit', function (e) {
        e.preventDefault();
        const name = (document.getElementById('profEditName').value || '').trim();
        const phone = (document.getElementById('profEditPhone').value || '').trim();
        const district = document.getElementById('profEditDistrict').value;
        if (!name || !phone) {
          layout.showToast('নাম এবং মোবাইল নম্বর আবশ্যক।', 'warning');
          return;
        }
        store.updateProfile({ name_bn: name, phone: phone, district_bn: district });
        layout.showToast('আপনার ব্যক্তিগত তথ্য সংরক্ষিত হয়েছে।', 'success');
      });
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initProfilePage);
  } else {
    initProfilePage();
  }
})();
