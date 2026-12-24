/* ==========================================================================
   SPHOTIK (স্ফটিক) — Dual-Path Membership Controller (membership.html)
   Path 1 (Book Contribution) & Path 2 (Library Development Fund) with
   mandatory login gate, repeatable book rows with photo preview, preset/custom
   fund selector, MFS copyable wallet numbers, and pending verification receipt.
   ========================================================================== */

(function () {
  'use strict';

  const FUND_PRESETS = [300, 500, 1000, 1500, 2000, 3000];

  const pageState = {
    selectedPath: null, // 'donate' | 'fund'
    fundAmount: 1000,
    selectedMfsId: 'bkash',
    rowCounter: 0
  };

  function initMembershipPage() {
    const data = window.SphotikData;
    const store = window.SphotikStore;
    const layout = window.SphotikLayout;
    if (!data || !store || !layout) return;

    populateDistricts(data);
    renderFundPresets(store);
    renderMfsOptions(data, layout);
    bindPathCards(data, store, layout);
    bindDonateForm(data, store, layout);
    bindFundForm(data, store, layout);

    // Pre-select path from ?mode=donate or ?mode=fund
    const params = new URLSearchParams(window.location.search);
    const mode = params.get('mode');
    if (mode === 'donate' || mode === 'fund') {
      pageState.selectedPath = mode;
    } else {
      pageState.selectedPath = 'donate';
    }

    // Seed first book row
    addBookRow(store);
    prefillContactFields(store);
    updateFundPreview(store);
    updateDonateSummary(store);
    syncVisibility(data, store, layout);

    document.addEventListener('sphotik:persona-change', function () {
      prefillContactFields(store);
      syncVisibility(data, store, layout);
    });
  }

  function populateDistricts(data) {
    const select = document.getElementById('donateDistrict');
    if (!select) return;
    select.innerHTML = data.BANGLADESH_DISTRICTS.map(function (dist) {
      return '<option value="' + dist + '">' + dist + '</option>';
    }).join('');
  }

  function prefillContactFields(store) {
    const user = store.getCurrentUser();
    const nameInput = document.getElementById('donateName');
    const phoneInput = document.getElementById('donatePhone');
    const distSelect = document.getElementById('donateDistrict');
    const fundPhoneInput = document.getElementById('fundSenderPhone');

    if (nameInput && !nameInput.value && user.name_bn) nameInput.value = user.name_bn;
    if (phoneInput && !phoneInput.value && user.phone) phoneInput.value = user.phone;
    if (distSelect && user.district_bn) distSelect.value = user.district_bn;
    if (fundPhoneInput && !fundPhoneInput.value && user.phone) fundPhoneInput.value = user.phone;
  }

  /* ------------------------------------------------------------------------
     Path Selection Cards
     ------------------------------------------------------------------------ */
  function bindPathCards(data, store, layout) {
    const cards = document.querySelectorAll('[data-membership-path]');
    cards.forEach(function (card) {
      function select() {
        pageState.selectedPath = card.getAttribute('data-membership-path');
        syncVisibility(data, store, layout);
      }
      card.addEventListener('click', select);
      card.addEventListener('keydown', function (e) {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          select();
        }
      });
    });
  }

  /* ------------------------------------------------------------------------
     State-Driven Visibility (Guest Gate / Active Banner / Pending Receipt / Forms)
     ------------------------------------------------------------------------ */
  function syncVisibility(data, store, layout) {
    const state = store.getState();
    const user = store.getCurrentUser();

    const activeBanner = document.getElementById('activeMemberBanner');
    const activeSummary = document.getElementById('activeMemberSummary');
    const pendingReceipt = document.getElementById('pendingReceiptSection');
    const pathSection = document.getElementById('membershipPathSection');
    const guestGate = document.getElementById('guestLoginGate');
    const guestGateBtn = document.getElementById('guestLoginGateBtn');
    const donateSection = document.getElementById('donateFormSection');
    const fundSection = document.getElementById('fundFormSection');

    // Update path card highlight
    document.querySelectorAll('[data-membership-path]').forEach(function (card) {
      const isSelected = card.getAttribute('data-membership-path') === pageState.selectedPath;
      card.classList.toggle('is-selected', isSelected);
      card.setAttribute('aria-pressed', isSelected ? 'true' : 'false');
    });

    // Reset all conditional blocks
    [activeBanner, pendingReceipt, guestGate, donateSection, fundSection].forEach(function (el) {
      if (el) el.classList.add('d-none');
    });
    if (pathSection) pathSection.classList.remove('d-none');

    // Case 1: Active Member
    if (store.isActiveMember()) {
      if (activeBanner) activeBanner.classList.remove('d-none');
      if (activeSummary && user.membership) {
        activeSummary.textContent =
          'ধরন: ' + user.membership.path_bn + ' · ধারের সীমা: ' +
          store.formatBDT(user.borrowLimitBDT) + ' (সর্বোচ্চ ' +
          store.toBnDigits(user.maxBorrowBooks) + 'টি বই) · মেয়াদ: ' +
          user.membership.end_date_bn + ' পর্যন্ত।';
      }
      return;
    }

    // Case 2: Pending Member with an already submitted application -> Step D Receipt
    if (store.isPending() && state.membershipApplication) {
      if (pathSection) pathSection.classList.add('d-none');
      renderPendingReceipt(state.membershipApplication, store, layout);
      if (pendingReceipt) pendingReceipt.classList.remove('d-none');
      return;
    }

    // Case 3: Guest -> Mandatory Login Gate (Step B)
    if (store.isGuest()) {
      if (guestGate) guestGate.classList.remove('d-none');
      if (guestGateBtn) {
        const modeParam = pageState.selectedPath ? '?mode=' + pageState.selectedPath : '';
        guestGateBtn.href = 'login.html?next=' + encodeURIComponent('membership.html' + modeParam);
      }
      return;
    }

    // Case 4: Logged-in Applicant (not yet active & no submitted application) -> Show selected form
    if (pageState.selectedPath === 'donate' && donateSection) {
      donateSection.classList.remove('d-none');
    } else if (pageState.selectedPath === 'fund' && fundSection) {
      fundSection.classList.remove('d-none');
    }
  }

  /* ------------------------------------------------------------------------
     Step D: Pending Admin Verification Receipt Card
     ------------------------------------------------------------------------ */
  function renderPendingReceipt(app, store, layout) {
    const container = document.getElementById('pendingReceiptSection');
    if (!container) return;

    const isDonate = app.path === 'donate';
    const limitBDT = Math.min(Number(app.amount_bdt || app.estimated_value_bdt || 0), 3000);

    const detailRows = isDonate
      ? '<tr><th>মাধ্যম</th><td>পুরোনো বই প্রদান</td></tr>' +
        '<tr><th>মোট বই</th><td>' + store.toBnDigits(app.books_count || 0) + 'টি বই</td></tr>' +
        '<tr><th>আনুমানিক মূল্য</th><td>' + store.formatBDT(app.estimated_value_bdt || 0) + '</td></tr>' +
        '<tr><th>সম্ভাব্য ধার সীমা</th><td>' + store.formatBDT(limitBDT) + ' (সর্বোচ্চ ৫টি বই)</td></tr>' +
        '<tr><th>বই হস্তান্তর</th><td>' + layout.escapeHtml(app.handover_bn || 'কুরিয়ারে পাঠাব') + '</td></tr>'
      : '<tr><th>মাধ্যম</th><td>লাইব্রেরি উন্নয়ন তহবিল</td></tr>' +
        '<tr><th>অবদানের পরিমাণ</th><td>' + store.formatBDT(app.amount_bdt || 0) + '</td></tr>' +
        '<tr><th>সম্ভাব্য ধার সীমা</th><td>' + store.formatBDT(limitBDT) + ' (সর্বোচ্চ ৫টি বই)</td></tr>' +
        '<tr><th>পেমেন্ট মাধ্যম</th><td>' + layout.escapeHtml(app.payment_method_bn || 'বিকাশ') + '</td></tr>' +
        '<tr><th>Transaction ID</th><td><code>' + layout.escapeHtml(app.trx_id || '—') + '</code></td></tr>';

    container.innerHTML =
      '<div class="sphotik-card p-4 p-md-5">' +
        '<div class="d-flex flex-wrap align-items-center justify-content-between gap-2 mb-3 pb-3 border-bottom">' +
          '<div>' +
            '<span class="sphotik-badge badge-amber mb-2"><i class="bi bi-clock" aria-hidden="true"></i> যাচাইকরণ অপেক্ষমাণ</span>' +
            '<h2 class="h4 mb-1">আপনার আবেদনটি গৃহীত হয়েছে — অ্যাডমিন যাচাইকরণ অপেক্ষমাণ</h2>' +
            '<div class="small text-muted-ink">আবেদন নম্বর: <strong>' + layout.escapeHtml(app.id || 'APP-২০২৬') + '</strong> · তারিখ: ' + layout.escapeHtml(app.submitted_at_bn || 'আজ') + '</div>' +
          '</div>' +
        '</div>' +
        '<div class="mb-4">' +
          '<table class="book-meta-table">' +
            '<tbody>' + detailRows + '</tbody>' +
          '</table>' +
        '</div>' +
        '<p class="small text-muted-ink mb-4">' +
          'আমাদের টিম আপনার তথ্য যাচাই করে সাধারণত ২৪ ঘণ্টার মধ্যে আপনার ৩ বছর মেয়াদি সদস্যপদ সক্রিয় করবে।' +
        '</p>' +
        '<div class="d-flex flex-wrap gap-2">' +
          '<a href="profile.html" class="btn btn-sphotik btn-pill">আমার প্রোফাইলে দেখুন</a>' +
          '<a href="catalog.html" class="btn btn-sphotik-outline btn-pill">লাইব্রেরি ঘুরে দেখুন</a>' +
          '<button type="button" id="editMembershipAppBtn" class="btn btn-ghost btn-sm ms-md-auto">আবেদন ফর্ম আবার দেখুন</button>' +
        '</div>' +
      '</div>';

    const editBtn = document.getElementById('editMembershipAppBtn');
    if (editBtn) {
      editBtn.addEventListener('click', function () {
        store.clearMembershipApplication();
        syncVisibility(window.SphotikData, store, layout);
      });
    }
  }

  /* ------------------------------------------------------------------------
     Form 1: Book Contribution Repeatable Rows & Live Summary
     ------------------------------------------------------------------------ */
  function addBookRow(store) {
    const container = document.getElementById('donateBookRows');
    if (!container) return;

    pageState.rowCounter += 1;
    const rowIdx = pageState.rowCounter;
    const rowEl = document.createElement('div');
    rowEl.className = 'donate-book-row';
    rowEl.dataset.bookRow = String(rowIdx);

    rowEl.innerHTML =
      '<div class="d-flex justify-content-between align-items-center mb-2">' +
        '<span class="small fw-semibold text-muted-ink" data-row-label>বই #' + store.toBnDigits(container.children.length + 1) + '</span>' +
        '<button type="button" class="btn btn-link btn-sm p-0 text-muted-ink text-decoration-none small" data-remove-row>' +
          '<i class="bi bi-trash3" aria-hidden="true"></i> মুছুন' +
        '</button>' +
      '</div>' +
      '<div class="row g-2">' +
        '<div class="col-md-4">' +
          '<input type="text" class="form-control form-control-sm" placeholder="বইয়ের নাম *" data-field="title" required>' +
        '</div>' +
        '<div class="col-md-3">' +
          '<input type="text" class="form-control form-control-sm" placeholder="লেখকের নাম *" data-field="author" required>' +
        '</div>' +
        '<div class="col-6 col-md-2">' +
          '<input type="text" inputmode="numeric" class="form-control form-control-sm" placeholder="মূল্য (৳) *" data-field="mrp" required>' +
        '</div>' +
        '<div class="col-6 col-md-3">' +
          '<select class="form-select form-select-sm" data-field="condition">' +
            '<option value="নতুনের মতো">নতুনের মতো</option>' +
            '<option value="ভালো" selected>ভালো</option>' +
            '<option value="পড়ার যোগ্য">পড়ার যোগ্য</option>' +
          '</select>' +
        '</div>' +
        '<div class="col-12 mt-2 d-flex align-items-center gap-3 flex-wrap">' +
          '<div class="flex-grow-1">' +
            '<label class="small text-muted-ink d-block mb-1">বইয়ের ছবি (ঐচ্ছিক)</label>' +
            '<input type="file" accept="image/*" class="form-control form-control-sm" data-field="photo">' +
          '</div>' +
          '<img src="" alt="বইয়ের প্রিভিউ" class="donate-photo-preview d-none" data-photo-preview>' +
        '</div>' +
      '</div>';

    container.appendChild(rowEl);

    const mrpInput = rowEl.querySelector('[data-field="mrp"]');
    if (mrpInput) {
      mrpInput.addEventListener('input', function () {
        updateDonateSummary(store);
      });
    }

    const photoInput = rowEl.querySelector('[data-field="photo"]');
    const photoPreview = rowEl.querySelector('[data-photo-preview]');
    if (photoInput && photoPreview) {
      photoInput.addEventListener('change', function () {
        const file = photoInput.files && photoInput.files[0];
        if (!file) {
          photoPreview.classList.add('d-none');
          photoPreview.src = '';
          return;
        }
        const reader = new FileReader();
        reader.onload = function (ev) {
          photoPreview.src = ev.target.result;
          photoPreview.classList.remove('d-none');
        };
        reader.readAsDataURL(file);
      });
    }

    const removeBtn = rowEl.querySelector('[data-remove-row]');
    if (removeBtn) {
      removeBtn.addEventListener('click', function () {
        if (container.children.length <= 1) return;
        rowEl.remove();
        refreshRowLabels(store);
        updateDonateSummary(store);
      });
    }

    refreshRowLabels(store);
    updateDonateSummary(store);
  }

  function refreshRowLabels(store) {
    const rows = document.querySelectorAll('#donateBookRows [data-book-row]');
    rows.forEach(function (row, idx) {
      const label = row.querySelector('[data-row-label]');
      const removeBtn = row.querySelector('[data-remove-row]');
      if (label) label.textContent = 'বই #' + store.toBnDigits(idx + 1);
      if (removeBtn) removeBtn.classList.toggle('d-none', rows.length <= 1);
    });
  }

  function parseNumericInput(val, store) {
    const cleaned = store.toEnDigits(String(val || '')).replace(/[^0-9]/g, '');
    return cleaned ? parseInt(cleaned, 10) : 0;
  }

  function collectDonateBooks(store) {
    const rows = document.querySelectorAll('#donateBookRows [data-book-row]');
    const books = [];
    rows.forEach(function (row) {
      const title = (row.querySelector('[data-field="title"]').value || '').trim();
      const author = (row.querySelector('[data-field="author"]').value || '').trim();
      const mrp = parseNumericInput(row.querySelector('[data-field="mrp"]').value, store);
      const condition = row.querySelector('[data-field="condition"]').value;
      books.push({ title_bn: title, author_bn: author, mrp: mrp, condition_bn: condition });
    });
    return books;
  }

  function updateDonateSummary(store) {
    const box = document.getElementById('donateLiveSummary');
    if (!box) return;
    const books = collectDonateBooks(store);
    const totalValue = books.reduce(function (s, b) { return s + b.mrp; }, 0);
    const limit = Math.min(totalValue, 3000);

    box.innerHTML =
      '<div class="d-flex flex-wrap align-items-center justify-content-between gap-2">' +
        '<div>' +
          'মোট বই: <strong>' + store.toBnDigits(books.length) + 'টি</strong>' +
          ' · আনুমানিক মূল্য: <strong>' + store.formatBDT(totalValue) + '</strong>' +
        '</div>' +
        '<div>' +
          'আপনার সম্ভাব্য ধার সীমা: <strong>' + store.formatBDT(limit) + '</strong> (সর্বোচ্চ ৫টি বই)' +
        '</div>' +
      '</div>';
  }

  function bindDonateForm(data, store, layout) {
    const addBtn = document.getElementById('addBookRowBtn');
    const form = document.getElementById('donateApplicationForm');
    if (addBtn) {
      addBtn.addEventListener('click', function () {
        addBookRow(store);
      });
    }

    if (form) {
      form.addEventListener('submit', function (e) {
        e.preventDefault();
        const errEl = document.getElementById('donateFormError');
        const name = (document.getElementById('donateName').value || '').trim();
        const phone = (document.getElementById('donatePhone').value || '').trim();
        const district = document.getElementById('donateDistrict').value;
        const address = (document.getElementById('donateAddress').value || '').trim();
        const agreed = document.getElementById('donateNonRefundable').checked;
        const handoverRadio = form.querySelector('input[name="handoverMethod"]:checked');
        const handoverVal = handoverRadio ? handoverRadio.value : 'courier';
        const books = collectDonateBooks(store);

        const validBooks = books.filter(function (b) {
          return b.title_bn && b.author_bn && b.mrp > 0;
        });

        if (!name || !phone || !address) {
          showFormError(errEl, 'অনুগ্রহ করে নাম, মোবাইল নম্বর এবং সম্পূর্ণ ঠিকানা পূরণ করুন।');
          return;
        }
        if (validBooks.length !== books.length || validBooks.length === 0) {
          showFormError(errEl, 'প্রতিটি বইয়ের নাম, লেখক এবং সঠিক মূল্য (৳) লিখুন।');
          return;
        }
        if (!agreed) {
          showFormError(errEl, 'আবেদন জমা দিতে অফেরতযোগ্য নীতিমালায় সম্মতি দিন।');
          return;
        }

        if (errEl) errEl.classList.add('d-none');
        const totalValue = validBooks.reduce(function (s, b) { return s + b.mrp; }, 0);

        store.submitMembershipApplication({
          path: 'donate',
          path_bn: 'বই প্রদান',
          name_bn: name,
          phone: phone,
          district_bn: district,
          address_bn: address,
          books_count: validBooks.length,
          estimated_value_bdt: totalValue,
          books: validBooks,
          handover_bn: handoverVal === 'dhaka_pickup' ? 'ঢাকায় পিকআপ অনুরোধ' : 'কুরিয়ারে পাঠাব'
        });

        layout.showToast('আপনার বই প্রদানের আবেদনটি গৃহীত হয়েছে।', 'success');
        syncVisibility(data, store, layout);
        window.scrollTo({ top: 0, behavior: 'smooth' });
      });
    }
  }

  /* ------------------------------------------------------------------------
     Form 2: Library Development Fund Selector & Manual MFS Payment
     ------------------------------------------------------------------------ */
  function renderFundPresets(store) {
    const wrap = document.getElementById('fundPresetChips');
    if (!wrap) return;

    wrap.innerHTML = FUND_PRESETS.map(function (amt) {
      const active = amt === pageState.fundAmount;
      return (
        '<button type="button" class="amount-chip ' + (active ? 'is-active' : '') + '" data-fund-preset="' + amt + '">' +
          store.formatBDT(amt) +
        '</button>'
      );
    }).join('');

    wrap.querySelectorAll('[data-fund-preset]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        pageState.fundAmount = Number(btn.getAttribute('data-fund-preset'));
        const input = document.getElementById('fundAmountInput');
        if (input) input.value = String(pageState.fundAmount);
        syncFundPresetHighlight();
        updateFundPreview(store);
      });
    });
  }

  function syncFundPresetHighlight() {
    document.querySelectorAll('[data-fund-preset]').forEach(function (btn) {
      const amt = Number(btn.getAttribute('data-fund-preset'));
      btn.classList.toggle('is-active', amt === pageState.fundAmount);
    });
  }

  function updateFundPreview(store) {
    const preview = document.getElementById('fundLimitPreview');
    if (!preview) return;
    const amt = pageState.fundAmount;
    const clamped = Math.max(300, Math.min(3000, amt || 0));

    if (amt < 300 || amt > 3000) {
      preview.className = 'sphotik-notice-amber mb-0 small';
      preview.innerHTML = 'অনুগ্রহ করে <strong>৳৩০০</strong> থেকে <strong>৳৩,০০০</strong>-এর মধ্যে একটি পরিমাণ দিন।';
      return;
    }

    preview.className = 'sphotik-notice mb-0 small';
    preview.innerHTML =
      'আপনার উন্নয়ন তহবিল অবদান: <strong>' + store.formatBDT(clamped) + '</strong> → ' +
      'একসাথে ধারের সীমা: <strong>' + store.formatBDT(clamped) + ' পর্যন্ত</strong> (সর্বোচ্চ ৫টি বই, ৩ বছর মেয়াদ)';
  }

  function renderMfsOptions(data, layout) {
    const grid = document.getElementById('mfsOptionsGrid');
    if (!grid) return;

    grid.innerHTML = data.PAYMENT_METHODS.map(function (m) {
      const selected = m.id === pageState.selectedMfsId;
      return (
        '<div class="col-4">' +
          '<button type="button" class="mfs-option-card w-100 text-start ' + (selected ? 'is-selected' : '') + '" data-mfs-id="' + layout.escapeHtml(m.id) + '">' +
            '<div class="fw-semibold small text-ink">' + layout.escapeHtml(m.name_bn) + '</div>' +
            '<div class="text-muted-ink" style="font-size: 0.74rem;">' + layout.escapeHtml(m.type_bn) + '</div>' +
          '</button>' +
        '</div>'
      );
    }).join('');

    grid.querySelectorAll('[data-mfs-id]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        pageState.selectedMfsId = btn.getAttribute('data-mfs-id');
        renderMfsOptions(data, layout);
        renderSelectedMfsDetails(data, layout);
      });
    });

    renderSelectedMfsDetails(data, layout);
  }

  function renderSelectedMfsDetails(data, layout) {
    const box = document.getElementById('selectedMfsDetails');
    if (!box) return;
    const m = data.PAYMENT_METHODS.find(function (item) {
      return item.id === pageState.selectedMfsId;
    }) || data.PAYMENT_METHODS[0];

    box.innerHTML =
      '<div class="d-flex flex-column flex-sm-row align-items-sm-center justify-content-between gap-2">' +
        '<div>' +
          '<div class="small text-muted-ink">' + layout.escapeHtml(m.name_bn) + ' নম্বর (' + layout.escapeHtml(m.type_bn) + ')</div>' +
          '<div class="h5 mb-1 font-sans-bn">' + layout.escapeHtml(m.account_number_bn) + '</div>' +
          '<div class="small text-muted-ink">' + layout.escapeHtml(m.instruction_bn) + '</div>' +
        '</div>' +
        '<button type="button" id="copyMfsNumberBtn" class="btn btn-ghost btn-sm flex-shrink-0">' +
          '<i class="bi bi-clipboard" aria-hidden="true"></i> নম্বর কপি করুন' +
        '</button>' +
      '</div>';

    const copyBtn = document.getElementById('copyMfsNumberBtn');
    if (copyBtn) {
      copyBtn.addEventListener('click', function () {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(m.account_number).catch(function () {});
        }
        layout.showToast(m.name_bn + ' নম্বর কপি করা হয়েছে: ' + m.account_number_bn, 'success');
      });
    }
  }

  function bindFundForm(data, store, layout) {
    const amountInput = document.getElementById('fundAmountInput');
    const form = document.getElementById('fundApplicationForm');

    if (amountInput) {
      amountInput.addEventListener('input', function () {
        pageState.fundAmount = parseNumericInput(amountInput.value, store);
        syncFundPresetHighlight();
        updateFundPreview(store);
      });
    }

    if (form) {
      form.addEventListener('submit', function (e) {
        e.preventDefault();
        const errEl = document.getElementById('fundFormError');
        const amt = pageState.fundAmount;
        const senderPhone = (document.getElementById('fundSenderPhone').value || '').trim();
        const trxId = (document.getElementById('fundTrxId').value || '').trim();
        const agreed = document.getElementById('fundNonRefundable').checked;

        if (amt < 300 || amt > 3000) {
          showFormError(errEl, 'অবদানের পরিমাণ অবশ্যই ৳৩০০ থেকে ৳৩,০০০-এর মধ্যে হতে হবে।');
          return;
        }
        if (!senderPhone || !trxId) {
          showFormError(errEl, 'অনুগ্রহ করে প্রেরকের মোবাইল নম্বর এবং Transaction ID লিখুন।');
          return;
        }
        if (!agreed) {
          showFormError(errEl, 'আবেদন জমা দিতে অফেরতযোগ্য নীতিমালায় সম্মতি দিন।');
          return;
        }

        if (errEl) errEl.classList.add('d-none');
        const mfs = data.PAYMENT_METHODS.find(function (m) {
          return m.id === pageState.selectedMfsId;
        }) || data.PAYMENT_METHODS[0];

        store.submitMembershipApplication({
          path: 'fund',
          path_bn: 'লাইব্রেরি উন্নয়ন তহবিল',
          amount_bdt: amt,
          payment_method_bn: mfs.name_bn,
          sender_phone: senderPhone,
          trx_id: trxId.toUpperCase()
        });

        layout.showToast('আপনার উন্নয়ন তহবিল আবেদনটি যাচাইয়ের জন্য জমা হয়েছে।', 'success');
        syncVisibility(data, store, layout);
        window.scrollTo({ top: 0, behavior: 'smooth' });
      });
    }
  }

  function showFormError(el, msg) {
    if (!el) return;
    el.textContent = msg;
    el.classList.remove('d-none');
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initMembershipPage);
  } else {
    initMembershipPage();
  }
})();
