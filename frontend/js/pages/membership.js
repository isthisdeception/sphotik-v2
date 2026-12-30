/* ==========================================================================
   SPHOTIK (স্ফটিক) — Minimal Membership Controller (membership.html)
   Single minimal form:
   - Name, Phone, optional WhatsApp
   - Dropdown: Book Donation ('donate') vs. Money ('fund')
     * Book Donation -> 2 radio buttons (Already donated / Want to donate)
     * Money -> 5 presets (৳300–৳2,500) + custom input + Send Money + TrxID
   ========================================================================== */

(function () {
  'use strict';

  const FUND_PRESETS = [300, 500, 1000, 1500, 2500];

  const pageState = {
    selectedPreset: null,
    selectedMfsId: '',
    paymentMethods: []
  };

  function getPaymentMethodsApiUrl() {
    if (window.SPHOTIK_API_BASE) {
      return window.SPHOTIK_API_BASE.replace(/\/$/, '') + '/api/payment-methods/';
    }
    if (window.location.port === '8000') {
      return '/api/payment-methods/';
    }
    return 'http://127.0.0.1:8000/api/payment-methods/';
  }

  function loadPaymentMethods(layout) {
    const grid = document.getElementById('mfsOptionsGrid');
    const box = document.getElementById('selectedMfsBox');
    if (box) {
      box.innerHTML = '<div class="small text-muted-ink">পেমেন্ট মাধ্যম লোড হচ্ছে...</div>';
    }
    fetch(getPaymentMethodsApiUrl())
      .then(function (res) { return res.json(); })
      .then(function (payload) {
        const list = (payload && Array.isArray(payload.payment_methods)) ? payload.payment_methods : [];
        pageState.paymentMethods = list;
        pageState.selectedMfsId = list.length ? list[0].id : '';
        renderMfsOptions(layout);
      })
      .catch(function () {
        pageState.paymentMethods = [];
        if (grid) grid.innerHTML = '';
        if (box) {
          box.innerHTML = '<div class="small text-muted-ink">ব্যাকএন্ড থেকে পেমেন্ট মাধ্যম লোড করা যায়নি।</div>';
        }
      });
  }

  function initMembershipPage() {
    const data = window.SphotikData;
    const store = window.SphotikStore;
    const layout = window.SphotikLayout;
    if (!data || !store || !layout) return;

    renderFundPresets(store);
    populateDonateDistricts(data);
    loadPaymentMethods(layout);
    bindFormInteractions(data, store, layout);

    // Pre-select dropdown if ?mode=donate or ?mode=fund is provided
    const params = new URLSearchParams(window.location.search);
    const mode = params.get('mode');
    const pathSelect = document.getElementById('membershipPathSelect');
    if (pathSelect && (mode === 'donate' || mode === 'fund')) {
      pathSelect.value = mode;
      syncPathFields();
    }

    prefillContactFields(store);
    syncVisibility(data, store, layout);

    document.addEventListener('sphotik:persona-change', function () {
      prefillContactFields(store);
      syncVisibility(data, store, layout);
    });
  }

  function prefillContactFields(store) {
    const user = store.getCurrentUser();
    const nameInput = document.getElementById('memberName');
    const phoneInput = document.getElementById('memberPhone');
    if (nameInput && !nameInput.value && user.name_bn && !store.isGuest()) {
      nameInput.value = user.name_bn;
    }
    if (phoneInput && !phoneInput.value && user.phone && !store.isGuest()) {
      phoneInput.value = user.phone;
    }
  }

  function populateDonateDistricts(data) {
    const sel = document.getElementById('donateDistrict');
    if (!sel || !data || !Array.isArray(data.BANGLADESH_DISTRICTS)) return;
    sel.innerHTML = data.BANGLADESH_DISTRICTS.map(function (d) {
      return '<option value="' + d + '">' + d + '</option>';
    }).join('');
  }

  function syncDonateAddressBox() {
    const box = document.getElementById('wantToDonateAddressBox');
    if (!box) return;
    const checked = document.querySelector('input[name="bookDonationStatus"]:checked');
    box.classList.toggle('d-none', !(checked && checked.value === 'want_to_donate'));
  }

  function syncPathFields() {
    const pathSelect = document.getElementById('membershipPathSelect');
    const donateFields = document.getElementById('donatePathFields');
    const fundFields = document.getElementById('fundPathFields');
    const val = pathSelect ? pathSelect.value : '';
    if (donateFields) donateFields.classList.toggle('d-none', val !== 'donate');
    if (fundFields) fundFields.classList.toggle('d-none', val !== 'fund');
    syncDonateAddressBox();
  }

  function syncVisibility(data, store, layout) {
    const state = store.getState();
    const user = store.getCurrentUser();

    const activeBanner = document.getElementById('activeMemberBanner');
    const activeSummary = document.getElementById('activeMemberSummary');
    const pendingReceipt = document.getElementById('pendingReceiptSection');
    const formSection = document.getElementById('membershipFormSection');

    [activeBanner, pendingReceipt, formSection].forEach(function (el) {
      if (el) el.classList.add('d-none');
    });

    if (store.isActiveMember()) {
      if (activeBanner) activeBanner.classList.remove('d-none');
      if (activeSummary && user.membership) {
        activeSummary.textContent =
          'ধারের সীমা: ' + store.formatBDT(user.borrowLimitBDT) +
          ' (সর্বোচ্চ ' + store.toBnDigits(user.maxBorrowBooks) + ' টি বই) · মেয়াদ: ' +
          user.membership.end_date_bn + ' পর্যন্ত।';
      }
      return;
    }

    if (store.isPending() && state.membershipApplication) {
      renderPendingReceipt(state.membershipApplication, store, layout);
      if (pendingReceipt) pendingReceipt.classList.remove('d-none');
      return;
    }

    if (formSection) formSection.classList.remove('d-none');
  }

  function renderPendingReceipt(app, store, layout) {
    const container = document.getElementById('pendingReceiptSection');
    if (!container) return;

    const isDonate = app.path === 'donate';
    const rows =
      '<tr><th>নাম</th><td>' + layout.escapeHtml(app.name_bn || '—') + '</td></tr>' +
      '<tr><th>ফোন নম্বর</th><td>' + layout.escapeHtml(store.toBnDigits(app.phone || '—')) + '</td></tr>' +
      (app.whatsapp_number
        ? '<tr><th>হোয়াটসঅ্যাপ</th><td>' + layout.escapeHtml(store.toBnDigits(app.whatsapp_number)) + '</td></tr>'
        : '') +
      '<tr><th>মাধ্যম</th><td>' + layout.escapeHtml(isDonate ? 'বই ডোনেশনের মাধ্যমে' : 'টাকা দিয়ে') + '</td></tr>' +
      (isDonate
        ? '<tr><th>অবস্থা</th><td>' + layout.escapeHtml(app.book_donation_status_bn || '—') + '</td></tr>' +
          (app.book_donation_status === 'want_to_donate' && app.address_bn
            ? '<tr><th>ঠিকানা</th><td>' + layout.escapeHtml(app.address_bn + (app.thana_bn ? ', ' + app.thana_bn : '') + (app.district_bn ? ', ' + app.district_bn : '')) + '</td></tr>'
            : '')
        : '<tr><th>পরিমাণ</th><td>' + store.formatBDT(app.amount_bdt || 0) + '</td></tr>' +
          '<tr><th>পেমেন্ট মাধ্যম</th><td>' + layout.escapeHtml(app.payment_method_bn || 'বিকাশ') + '</td></tr>' +
          '<tr><th>Transaction ID</th><td><code>' + layout.escapeHtml(app.trx_id || '—') + '</code></td></tr>');

    const showAccountPrompt = Boolean(app.submitted_as_guest);
    const trackingBoxHtml = showAccountPrompt
      ? '<div class="p-3 bg-paper border rounded mb-4">' +
          '<div class="small fw-semibold text-ink mb-1">' +
            '<i class="bi bi-person-check me-1 text-brand" aria-hidden="true"></i>' +
            'আবেদনের অবস্থা ট্র্যাক করতে চান?' +
          '</div>' +
          '<p class="small text-muted-ink mb-3">' +
            'ইতিমধ্যে আমাদের ওয়েবসাইটে অ্যাকাউন্ট থাকলে লগইন করে প্রোফাইলে গিয়ে আপনার আবেদনের অবস্থা দেখতে পারবেন। আর অ্যাকাউন্ট না থাকলে নতুন অ্যাকাউন্ট তৈরি করে নিন।' +
          '</p>' +
          '<div class="d-flex flex-wrap gap-2">' +
            '<a href="signup.html?next=profile.html" class="btn btn-sphotik btn-sm btn-pill px-3">নতুন অ্যাকাউন্ট তৈরি করুন</a>' +
            '<a href="login.html?next=profile.html" class="btn btn-sphotik-outline btn-sm btn-pill px-3">লগইন করে প্রোফাইল দেখুন</a>' +
          '</div>' +
        '</div>'
      : '';

    container.innerHTML =
      '<div class="sphotik-card p-4 p-md-5">' +
        '<div class="mb-3 pb-3 border-bottom">' +
          '<span class="sphotik-badge badge-amber mb-2"><i class="bi bi-clock" aria-hidden="true"></i> যাচাইকরণ অপেক্ষমাণ</span>' +
          '<h2 class="h4 mb-1">আপনার আবেদনটি গৃহীত হয়েছে</h2>' +
          '<div class="small text-muted-ink">আবেদন নম্বর: <strong>' + layout.escapeHtml(app.id || 'APP-2026') + '</strong> · ' + layout.escapeHtml(app.submitted_at_bn || 'আজ') + '</div>' +
        '</div>' +
        '<table class="book-meta-table mb-4"><tbody>' + rows + '</tbody></table>' +
        '<p class="small text-muted-ink mb-4">অ্যাডমিন আপনার তথ্য যাচাই করে শীঘ্রই সদস্যপদ নিশ্চিত করবেন।</p>' +
        trackingBoxHtml +
        '<div class="d-flex flex-wrap gap-2">' +
          (!showAccountPrompt ? '<a href="profile.html" class="btn btn-sphotik btn-sm btn-pill px-4">আমার প্রোফাইলে দেখুন</a>' : '') +
          '<a href="catalog.html" class="btn btn-sphotik-outline btn-sm btn-pill px-4">লাইব্রেরি ঘুরে দেখুন</a>' +
          '<button type="button" id="resetMembershipAppBtn" class="btn btn-ghost btn-sm ms-auto">নতুন আবেদন</button>' +
        '</div>' +
      '</div>';

    const resetBtn = document.getElementById('resetMembershipAppBtn');
    if (resetBtn) {
      resetBtn.addEventListener('click', function () {
        store.clearMembershipApplication();
        syncVisibility(window.SphotikData, store, layout);
      });
    }
  }

  function renderFundPresets(store) {
    const wrap = document.getElementById('fundPresetChips');
    if (!wrap) return;

    wrap.innerHTML = FUND_PRESETS.map(function (amt) {
      return (
        '<button type="button" class="amount-chip" data-fund-preset="' + amt + '">' +
          store.formatBDT(amt) +
        '</button>'
      );
    }).join('');

    wrap.querySelectorAll('[data-fund-preset]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        pageState.selectedPreset = Number(btn.getAttribute('data-fund-preset'));
        wrap.querySelectorAll('[data-fund-preset]').forEach(function (b) {
          b.classList.toggle('is-active', b === btn);
        });
        const customInput = document.getElementById('customAmountInput');
        if (customInput) customInput.value = '';
      });
    });
  }

  function renderMfsOptions(layout) {
    const grid = document.getElementById('mfsOptionsGrid');
    const box = document.getElementById('selectedMfsBox');
    if (!grid) return;

    if (!pageState.paymentMethods.length) {
      grid.innerHTML = '';
      if (box) {
        box.innerHTML = '<div class="small text-muted-ink">এই মুহূর্তে কোনো পেমেন্ট মাধ্যম সক্রিয় নেই।</div>';
      }
      return;
    }

    grid.innerHTML = pageState.paymentMethods.map(function (m) {
      const selected = m.id === pageState.selectedMfsId;
      return (
        '<div class="col-6 col-sm-4">' +
          '<button type="button" class="mfs-option-card w-100 text-center py-2 ' + (selected ? 'is-selected' : '') + '" data-mfs-id="' + layout.escapeHtml(m.id) + '">' +
            '<div class="fw-semibold small text-ink">' + layout.escapeHtml(m.name_bn) + '</div>' +
          '</button>' +
        '</div>'
      );
    }).join('');

    grid.querySelectorAll('[data-mfs-id]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        pageState.selectedMfsId = btn.getAttribute('data-mfs-id');
        renderMfsOptions(layout);
        renderSelectedMfsDetails(layout);
      });
    });

    renderSelectedMfsDetails(layout);
  }

  function renderSelectedMfsDetails(layout) {
    const box = document.getElementById('selectedMfsBox');
    if (!box || !pageState.paymentMethods.length) return;
    const m = pageState.paymentMethods.find(function (item) {
      return item.id === pageState.selectedMfsId;
    }) || pageState.paymentMethods[0];

    box.innerHTML =
      '<div class="d-flex align-items-center justify-content-between gap-2 flex-wrap">' +
        '<div>' +
          '<div class="small text-muted-ink">' + layout.escapeHtml(m.name_bn) + ' · ' + layout.escapeHtml(m.type_bn) + '</div>' +
          '<div class="fw-semibold fs-6 font-sans-bn text-ink">' + layout.escapeHtml(m.account_number_bn) + '</div>' +
        '</div>' +
        '<button type="button" id="copyMfsNumberBtn" class="btn btn-ghost btn-sm">' +
          '<i class="bi bi-clipboard" aria-hidden="true"></i> কপি' +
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

  function parseNumericInput(val, store) {
    const cleaned = store.toEnDigits(String(val || '')).replace(/[^0-9]/g, '');
    return cleaned ? parseInt(cleaned, 10) : 0;
  }

  function bindFormInteractions(data, store, layout) {
    const pathSelect = document.getElementById('membershipPathSelect');
    const customInput = document.getElementById('customAmountInput');
    const form = document.getElementById('minimalMembershipForm');
    const errEl = document.getElementById('membershipFormError');

    if (pathSelect) {
      pathSelect.addEventListener('change', function () {
        syncPathFields();
        if (errEl) errEl.classList.add('d-none');
      });
    }

    document.querySelectorAll('input[name="bookDonationStatus"]').forEach(function (radio) {
      radio.addEventListener('change', function () {
        syncDonateAddressBox();
        if (errEl) errEl.classList.add('d-none');
      });
    });

    if (customInput) {
      customInput.addEventListener('input', function () {
        if ((customInput.value || '').trim()) {
          pageState.selectedPreset = null;
          document.querySelectorAll('[data-fund-preset]').forEach(function (b) {
            b.classList.remove('is-active');
          });
        }
      });
    }

    if (form) {
      form.addEventListener('submit', function (e) {
        e.preventDefault();
        const name = (document.getElementById('memberName').value || '').trim();
        const phone = (document.getElementById('memberPhone').value || '').trim();
        const whatsapp = (document.getElementById('memberWhatsapp').value || '').trim();
        const path = pathSelect ? pathSelect.value : '';

        if (!name) {
          showError(errEl, 'অনুগ্রহ করে আপনার নাম লিখুন।');
          return;
        }
        if (!phone) {
          showError(errEl, 'অনুগ্রহ করে আপনার ফোন নম্বর লিখুন।');
          return;
        }
        if (path !== 'donate' && path !== 'fund') {
          showError(errEl, 'অনুগ্রহ করে সদস্য হওয়ার মাধ্যম নির্বাচন করুন।');
          return;
        }
        const rulesCheck = document.getElementById('membershipRulesAccept');
        if (rulesCheck && !rulesCheck.checked) {
          showError(errEl, 'আবেদন জমা দিতে অনুগ্রহ করে নিয়মাবলিতে সম্মতি (চেকবক্স) দিন।');
          return;
        }

        if (path === 'donate') {
          const checkedRadio = form.querySelector('input[name="bookDonationStatus"]:checked');
          if (!checkedRadio) {
            showError(errEl, 'অনুগ্রহ করে বই ডোনেশনের অবস্থা নির্বাচন করুন।');
            return;
          }

          const statusVal = checkedRadio.value;
          let district = '';
          let thana = '';
          let address = '';
          if (statusVal === 'want_to_donate') {
            district = (document.getElementById('donateDistrict').value || '').trim();
            thana = (document.getElementById('donateThana').value || '').trim();
            address = (document.getElementById('donateAddress').value || '').trim();
            if (!district || !thana || !address) {
              showError(errEl, 'বই ডোনেট করার জন্য অনুগ্রহ করে জেলা, থানা এবং বিস্তারিত ঠিকানা লিখুন।');
              return;
            }
          }
          if (errEl) errEl.classList.add('d-none');

          const wasGuest = store.isGuest();
          store.submitMembershipApplication({
            path: 'donate',
            path_bn: 'বই ডোনেশনের মাধ্যমে',
            name_bn: name,
            phone: phone,
            whatsapp_number: whatsapp,
            book_donation_status: statusVal,
            book_donation_status_bn: statusVal === 'already_donated'
              ? 'ইতিমধ্যে বই ডোনেট করেছি'
              : 'বই ডোনেট করতে চাই',
            district_bn: district,
            thana_bn: thana,
            address_bn: address,
            submitted_as_guest: wasGuest
          });
        } else {
          const customAmt = parseNumericInput(customInput ? customInput.value : '', store);
          const amount = customAmt > 0 ? customAmt : (pageState.selectedPreset || 0);
          const trxId = (document.getElementById('memberTrxId').value || '').trim();

          if (amount < 300) {
            showError(errEl, 'অনুগ্রহ করে সর্বনিম্ন ৳300 বা তার বেশি একটি পরিমাণ নির্বাচন করুন অথবা লিখুন।');
            return;
          }
          if (!trxId) {
            showError(errEl, 'অনুগ্রহ করে সেন্ড মানি করার পর Transaction ID লিখুন।');
            return;
          }
          if (errEl) errEl.classList.add('d-none');

          const mfs = pageState.paymentMethods.find(function (m) {
            return m.id === pageState.selectedMfsId;
          }) || pageState.paymentMethods[0];

          const wasGuest = store.isGuest();
          store.submitMembershipApplication({
            path: 'fund',
            path_bn: 'টাকা দিয়ে',
            name_bn: name,
            phone: phone,
            whatsapp_number: whatsapp,
            amount_bdt: amount,
            payment_method_bn: mfs ? mfs.name_bn : 'মোবাইল ব্যাংকিং',
            trx_id: trxId.toUpperCase(),
            submitted_as_guest: wasGuest
          });
        }

        layout.showToast('আপনার সদস্যপদের আবেদনটি গৃহীত হয়েছে।', 'success');
        syncVisibility(data, store, layout);
        window.scrollTo({ top: 0, behavior: 'smooth' });
      });
    }
  }

  function showError(el, msg) {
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
