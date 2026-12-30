/* ==========================================================================
   SPHOTIK (স্ফটিক) — Single-Page Checkout Controller (checkout.html)
   Saved or inline address selection, Dhaka inside/outside courier pricing,
   COD or MFS advance payment, sticky itemized breakdown, and order receipt.
   ========================================================================== */

(function () {
  'use strict';

  const checkoutState = {
    selectedAddressId: null,
    useNewAddress: false,
    courierZone: 'dhaka_inside', // 'dhaka_inside' | 'dhaka_outside'
    paymentMethod: 'cod',        // 'cod' | 'mfs'
    selectedMfsId: '',
    paymentMethods: [],
    orderConfirmed: false
  };

  function initCheckoutPage() {
    const data = window.SphotikData;
    const store = window.SphotikStore;
    const layout = window.SphotikLayout;
    if (!data || !store || !layout) return;

    populateDivisionAndDistrict(data);
    loadCheckoutPaymentMethods(data, layout);
    loadCheckoutCourierFees(data, store, layout);
    bindControls(data, store, layout);
    renderCheckoutView(data, store, layout);

    store.subscribe(function () {
      if (!checkoutState.orderConfirmed) {
        renderCheckoutView(data, store, layout);
      }
    });

    document.addEventListener('sphotik:persona-change', function () {
      checkoutState.orderConfirmed = false;
      checkoutState.selectedAddressId = null;
      renderCheckoutView(data, store, layout);
    });
  }

  function populateDivisionAndDistrict(data) {
    const divSel = document.getElementById('newAddrDivision');
    const distSel = document.getElementById('newAddrDistrict');
    if (divSel) {
      divSel.innerHTML = data.BANGLADESH_DIVISIONS.map(function (d) {
        return '<option value="' + d + '">' + d + '</option>';
      }).join('');
    }
    if (distSel) {
      distSel.innerHTML = data.BANGLADESH_DISTRICTS.map(function (d) {
        return '<option value="' + d + '">' + d + '</option>';
      }).join('');
    }
  }

  function renderCheckoutView(data, store, layout) {
    const gateEl = document.getElementById('checkoutGateSection');
    const receiptEl = document.getElementById('checkoutReceiptSection');
    const formEl = document.getElementById('checkoutForm');
    if (!gateEl || !formEl) return;

    if (checkoutState.orderConfirmed) {
      gateEl.classList.add('d-none');
      formEl.classList.add('d-none');
      if (receiptEl) receiptEl.classList.remove('d-none');
      return;
    }

    if (receiptEl) receiptEl.classList.add('d-none');

    const borrowBooks = store.getBorrowCartBooks();
    const buyItems = store.getBuyCartItems();

    // Gate 0: Account required for ALL orders (borrow or buy)
    if (store.isGuest()) {
      formEl.classList.add('d-none');
      gateEl.classList.remove('d-none');
      gateEl.innerHTML =
        '<div class="sphotik-card p-5 text-center mx-auto" style="max-width: 560px;">' +
          '<i class="bi bi-person-check fs-2 text-brand d-block mb-2" aria-hidden="true"></i>' +
          '<h2 class="h4 mb-2">অর্ডার করতে লগইন বা অ্যাকাউন্ট তৈরি করুন</h2>' +
          '<p class="small text-muted-ink mb-4">বই ধার নিতে অথবা নতুন কপি কিনতে আগে লগইন করুন বা একটি ফ্রি অ্যাকাউন্ট তৈরি করুন (শুধু বই কেনার জন্য লাইব্রেরি সদস্যপদ বাধ্যতামূলক নয়)।</p>' +
          '<div class="d-flex justify-content-center gap-2 flex-wrap">' +
            '<a href="login.html" class="btn btn-sphotik btn-pill px-4">লগইন করুন</a>' +
            '<a href="signup.html" class="btn btn-sphotik-outline btn-pill px-4">নতুন অ্যাকাউন্ট তৈরি করুন</a>' +
          '</div>' +
        '</div>';
      return;
    }

    // Gate 1: Empty cart
    if (borrowBooks.length === 0 && buyItems.length === 0) {
      formEl.classList.add('d-none');
      gateEl.classList.remove('d-none');
      gateEl.innerHTML =
        '<div class="sphotik-card p-5 text-center">' +
          '<i class="bi bi-bag fs-2 text-muted-ink d-block mb-2" aria-hidden="true"></i>' +
          '<h2 class="h4 mb-2">আপনার চেকআউট তালিকা খালি</h2>' +
          '<p class="small text-muted-ink mb-4">চেকআউট করতে লাইব্রেরি থেকে পছন্দের বই বাছাই করুন।</p>' +
          '<a href="catalog.html" class="btn btn-sphotik btn-pill">লাইব্রেরি থেকে বই বাছাই করুন</a>' +
        '</div>';
      return;
    }

    // Gate 2: Non-active member trying to borrow
    if (borrowBooks.length > 0 && !store.isActiveMember()) {
      formEl.classList.add('d-none');
      gateEl.classList.remove('d-none');
      const isPending = store.isPending();
      gateEl.innerHTML =
        '<div class="sphotik-card p-5 text-center">' +
          '<i class="bi bi-shield-lock fs-2 text-brand d-block mb-2" aria-hidden="true"></i>' +
          '<h2 class="h4 mb-2">' + (isPending ? 'আপনার সদস্যপদ যাচাইকরণ অপেক্ষমাণ' : 'বই ধার নিতে সক্রিয় সদস্য হতে হবে') + '</h2>' +
          '<p class="small text-muted-ink mb-4">' +
            (isPending
              ? 'অ্যাডমিন যাচাই সম্পন্ন হলেই আপনি বই ধার নিতে পারবেন।'
              : 'বই ধার নিতে আগে লগইন করে স্ফটিক-এর সদস্য হোন।') +
          '</p>' +
          '<div class="d-flex justify-content-center gap-2 flex-wrap">' +
            '<a href="' + (isPending ? 'profile.html' : 'membership.html') + '" class="btn btn-sphotik btn-pill">' +
              (isPending ? 'আবেদনের অবস্থা দেখুন' : 'সদস্য হোন') +
            '</a>' +
            '<a href="catalog.html" class="btn btn-ghost btn-pill">লাইব্রেরি দেখুন</a>' +
          '</div>' +
        '</div>';
      return;
    }

    // Ready -> Show Checkout Form
    gateEl.classList.add('d-none');
    formEl.classList.remove('d-none');

    renderAddresses(store, layout);
    syncCourierZoneUI();
    syncPaymentUI(data, layout);
    renderOrderSummary(data, store, layout);
  }

  /* ------------------------------------------------------------------------
     1. Saved Addresses & Inline New Address Toggle
     ------------------------------------------------------------------------ */
  function renderAddresses(store, layout) {
    const listEl = document.getElementById('savedAddressesList');
    const inlineEl = document.getElementById('newAddressInlineForm');
    const toggleBtn = document.getElementById('toggleNewAddressBtn');
    if (!listEl) return;

    const addresses = store.getState().addresses || [];
    if (addresses.length === 0) {
      checkoutState.useNewAddress = true;
    } else if (!checkoutState.selectedAddressId && !checkoutState.useNewAddress) {
      const def = addresses.find(function (a) { return a.is_default; }) || addresses[0];
      checkoutState.selectedAddressId = def.id;
      checkoutState.courierZone = def.district_bn === 'ঢাকা' ? 'dhaka_inside' : 'dhaka_outside';
    }

    if (addresses.length === 0) {
      listEl.innerHTML = '<div class="small text-muted-ink">কোনো সংরক্ষিত ঠিকানা নেই। নিচে ডেলিভারি ঠিকানা লিখুন।</div>';
    } else {
      const canDelete = addresses.length > 1;
      listEl.innerHTML = addresses.map(function (addr) {
        const selected = !checkoutState.useNewAddress && checkoutState.selectedAddressId === addr.id;
        return (
          '<label class="checkout-choice-card ' + (selected ? 'is-selected' : '') + '" data-addr-card="' + layout.escapeHtml(addr.id) + '">' +
            '<input class="form-check-input mt-1" type="radio" name="savedAddress" value="' + layout.escapeHtml(addr.id) + '" ' + (selected ? 'checked' : '') + '>' +
            '<span class="flex-grow-1 min-w-0">' +
              '<span class="d-flex align-items-center gap-2">' +
                '<strong class="small text-ink">' + layout.escapeHtml(addr.label_bn || addr.district_bn) + '</strong>' +
                (addr.is_default ? '<span class="sphotik-badge badge-sage" style="font-size: 0.68rem;">প্রধান</span>' : '') +
              '</span>' +
              '<span class="small text-muted-ink d-block">' +
                layout.escapeHtml(addr.address_line_bn) + ', ' + layout.escapeHtml(addr.area_bn) + ', ' + layout.escapeHtml(addr.district_bn) +
              '</span>' +
              '<span class="small text-muted-ink d-block">' + layout.escapeHtml(addr.phone) + '</span>' +
            '</span>' +
            (canDelete
              ? '<button type="button" class="cart-remove-btn" data-delete-addr-id="' + layout.escapeHtml(addr.id) + '" aria-label="ঠিকানা মুছুন" title="ঠিকানা মুছুন"><i class="bi bi-trash3" aria-hidden="true"></i></button>'
              : '') +
          '</label>'
        );
      }).join('');

      listEl.querySelectorAll('input[name="savedAddress"]').forEach(function (radio) {
        radio.addEventListener('change', function () {
          checkoutState.useNewAddress = false;
          checkoutState.selectedAddressId = radio.value;
          const chosen = addresses.find(function (a) { return a.id === radio.value; });
          if (chosen) {
            checkoutState.courierZone = chosen.district_bn === 'ঢাকা' ? 'dhaka_inside' : 'dhaka_outside';
          }
          renderAddresses(store, layout);
          syncCourierZoneUI();
          renderOrderSummary(window.SphotikData, store, layout);
        });
      });

      listEl.querySelectorAll('[data-delete-addr-id]').forEach(function (btn) {
        btn.addEventListener('click', function (e) {
          e.preventDefault();
          e.stopPropagation();
          const delId = btn.getAttribute('data-delete-addr-id');
          store.removeAddress(delId);
          if (checkoutState.selectedAddressId === delId) {
            checkoutState.selectedAddressId = null;
          }
          renderAddresses(store, layout);
          syncCourierZoneUI();
          renderOrderSummary(window.SphotikData, store, layout);
          layout.showToast('ঠিকানাটি মুছে ফেলা হয়েছে।', 'info');
        });
      });
    }

    if (inlineEl) {
      inlineEl.classList.toggle('d-none', !checkoutState.useNewAddress);
    }
    if (toggleBtn) {
      toggleBtn.classList.toggle('d-none', addresses.length === 0);
      toggleBtn.innerHTML = checkoutState.useNewAddress
        ? '<i class="bi bi-check2" aria-hidden="true"></i> সংরক্ষিত ঠিকানা'
        : '<i class="bi bi-plus-lg" aria-hidden="true"></i> নতুন ঠিকানা';
    }
  }

  /* ------------------------------------------------------------------------
     2. Courier Zone & Payment UI Sync
     ------------------------------------------------------------------------ */
  function syncCourierZoneUI() {
    const insideRadio = document.querySelector('input[name="courierZone"][value="dhaka_inside"]');
    const outsideRadio = document.querySelector('input[name="courierZone"][value="dhaka_outside"]');
    const insideCard = document.getElementById('zoneCardInside');
    const outsideCard = document.getElementById('zoneCardOutside');

    if (insideRadio) insideRadio.checked = checkoutState.courierZone === 'dhaka_inside';
    if (outsideRadio) outsideRadio.checked = checkoutState.courierZone === 'dhaka_outside';
    if (insideCard) insideCard.classList.toggle('is-selected', checkoutState.courierZone === 'dhaka_inside');
    if (outsideCard) outsideCard.classList.toggle('is-selected', checkoutState.courierZone === 'dhaka_outside');
  }

  function syncPaymentUI(data, layout) {
    const codCard = document.getElementById('payCardCod');
    const mfsCard = document.getElementById('payCardMfs');
    const mfsPanel = document.getElementById('checkoutMfsPanel');

    if (codCard) codCard.classList.toggle('is-selected', checkoutState.paymentMethod === 'cod');
    if (mfsCard) mfsCard.classList.toggle('is-selected', checkoutState.paymentMethod === 'mfs');
    if (mfsPanel) mfsPanel.classList.toggle('d-none', checkoutState.paymentMethod !== 'mfs');

    if (checkoutState.paymentMethod === 'mfs') {
      renderCheckoutMfs(data, layout);
    }
  }

  function getBackendApiBase() {
    if (window.SPHOTIK_API_BASE) {
      return window.SPHOTIK_API_BASE.replace(/\/$/, '');
    }
    if (window.location.port === '8000') {
      return '';
    }
    return 'http://127.0.0.1:8000';
  }

  function getPaymentMethodsApiUrl() {
    return getBackendApiBase() + '/api/payment-methods/';
  }

  function loadCheckoutCourierFees(data, store, layout) {
    fetch(getBackendApiBase() + '/api/courier-fees/')
      .then(function (res) { return res.json(); })
      .then(function (payload) {
        const cf = payload && payload.courier_fees;
        if (!cf) return;
        if (data && data.BUSINESS_RULES) {
          data.BUSINESS_RULES.COURIER_DHAKA_INSIDE_BDT = cf.courier_dhaka_inside_bdt;
          data.BUSINESS_RULES.COURIER_DHAKA_OUTSIDE_BDT = cf.courier_dhaka_outside_bdt;
          data.BUSINESS_RULES.SERVICE_FEE_BDT = cf.service_fee_bdt;
        }
        const inPrice = store.formatBDT(cf.courier_dhaka_inside_bdt);
        const inSend = store.formatBDT(cf.dhaka_inside_send_fee_bdt);
        const inRet = store.formatBDT(cf.dhaka_inside_return_fee_bdt);
        const outPrice = store.formatBDT(cf.courier_dhaka_outside_bdt);
        const outSend = store.formatBDT(cf.dhaka_outside_send_fee_bdt);
        const outRet = store.formatBDT(cf.dhaka_outside_return_fee_bdt);
        const elInTitle = document.getElementById('zoneInsideTitle');
        const elInPrice = document.getElementById('zoneInsidePrice');
        const elInNote = document.getElementById('zoneInsideNote');
        const elOutTitle = document.getElementById('zoneOutsideTitle');
        const elOutPrice = document.getElementById('zoneOutsidePrice');
        const elOutNote = document.getElementById('zoneOutsideNote');
        if (elInTitle) elInTitle.textContent = 'ঢাকার ভেতরে: ' + inPrice + ' (পাঠানো ' + inSend + ' + ফেরত ' + inRet + ')';
        if (elInPrice) elInPrice.textContent = inPrice;
        if (elInNote && cf.dhaka_inside_note_bn) elInNote.textContent = cf.dhaka_inside_note_bn;
        if (elOutTitle) elOutTitle.textContent = 'ঢাকার বাইরে: ' + outPrice + ' (পাঠানো ' + outSend + ' + ফেরত ' + outRet + ')';
        if (elOutPrice) elOutPrice.textContent = outPrice;
        if (elOutNote && cf.dhaka_outside_note_bn) elOutNote.textContent = cf.dhaka_outside_note_bn;
        renderOrderSummary(data, store, layout);
      })
      .catch(function () {});
  }

  function loadCheckoutPaymentMethods(data, layout) {
    fetch(getPaymentMethodsApiUrl())
      .then(function (res) { return res.json(); })
      .then(function (payload) {
        const list = (payload && Array.isArray(payload.payment_methods)) ? payload.payment_methods : [];
        checkoutState.paymentMethods = list;
        checkoutState.selectedMfsId = list.length ? list[0].id : '';
        if (checkoutState.paymentMethod === 'mfs') {
          renderCheckoutMfs(data, layout);
        }
      })
      .catch(function () {
        checkoutState.paymentMethods = [];
      });
  }

  function renderCheckoutMfs(data, layout) {
    const grid = document.getElementById('checkoutMfsOptions');
    const box = document.getElementById('checkoutMfsNumberBox');
    if (!grid || !box) return;

    const list = checkoutState.paymentMethods || [];
    if (!list.length) {
      grid.innerHTML = '';
      box.innerHTML = '<div class="small text-muted-ink">ব্যাকএন্ড থেকে কোনো সক্রিয় পেমেন্ট মাধ্যম পাওয়া যায়নি।</div>';
      return;
    }

    grid.innerHTML = list.map(function (m) {
      const selected = m.id === checkoutState.selectedMfsId;
      return (
        '<div class="col-6 col-sm-4">' +
          '<button type="button" class="mfs-option-card w-100 text-start ' + (selected ? 'is-selected' : '') + '" data-co-mfs="' + layout.escapeHtml(m.id) + '">' +
            '<div class="fw-semibold small text-ink">' + layout.escapeHtml(m.name_bn) + '</div>' +
            '<div class="text-muted-ink" style="font-size: 0.72rem;">' + layout.escapeHtml(m.type_bn) + '</div>' +
          '</button>' +
        '</div>'
      );
    }).join('');

    grid.querySelectorAll('[data-co-mfs]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        checkoutState.selectedMfsId = btn.getAttribute('data-co-mfs');
        renderCheckoutMfs(data, layout);
      });
    });

    const active = list.find(function (m) {
      return m.id === checkoutState.selectedMfsId;
    }) || list[0];

    box.innerHTML =
      '<div class="d-flex flex-column flex-sm-row align-items-sm-center justify-content-between gap-2">' +
        '<div>' +
          '<div class="small text-muted-ink">' + layout.escapeHtml(active.name_bn) + ' নম্বর</div>' +
          '<div class="fw-semibold">' + layout.escapeHtml(active.account_number_bn) + '</div>' +
        '</div>' +
        '<button type="button" id="coCopyMfsBtn" class="btn btn-ghost btn-sm">' +
          '<i class="bi bi-clipboard" aria-hidden="true"></i> কপি করুন' +
        '</button>' +
      '</div>';

    const copyBtn = document.getElementById('coCopyMfsBtn');
    if (copyBtn) {
      copyBtn.addEventListener('click', function () {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(active.account_number).catch(function () {});
        }
        layout.showToast(active.name_bn + ' নম্বর কপি করা হয়েছে।', 'success');
      });
    }
  }

  /* ------------------------------------------------------------------------
     3. Sticky Order Summary & Itemized Breakdown
     ------------------------------------------------------------------------ */
  function renderOrderSummary(data, store, layout) {
    const itemsEl = document.getElementById('checkoutItemsList');
    const breakdownEl = document.getElementById('checkoutBreakdown');
    if (!itemsEl || !breakdownEl) return;

    const rules = data.BUSINESS_RULES;
    const borrowBooks = store.getBorrowCartBooks();
    const buyItems = store.getBuyCartItems();

    let itemsHtml = '';

    if (borrowBooks.length > 0) {
      itemsHtml +=
        '<div class="mb-3">' +
          '<div class="small fw-semibold text-muted-ink mb-2">ধারের বই (30 দিন · ' + store.toBnDigits(borrowBooks.length) + ' টি)</div>' +
          borrowBooks.map(function (b) {
            return (
              '<div class="cart-item-row py-2">' +
                '<div class="cart-thumb">' + layout.renderBookCover(b, { size: 'xs' }) + '</div>' +
                '<div class="flex-grow-1 min-w-0">' +
                  '<div class="small fw-semibold text-truncate">' + layout.escapeHtml(b.title_bn) + '</div>' +
                  '<div class="small text-muted-ink text-truncate">' + layout.escapeHtml(b.author_bn) + '</div>' +
                '</div>' +
                '<span class="small text-muted-ink flex-shrink-0">' + store.formatBDT(b.mrp) + '</span>' +
              '</div>'
            );
          }).join('') +
        '</div>';
    }

    if (buyItems.length > 0) {
      itemsHtml +=
        '<div>' +
          '<div class="d-flex justify-content-between align-items-center mb-2">' +
            '<span class="small fw-semibold text-muted-ink">কেনার নতুন বই (স্থায়ী মালিকানা)</span>' +
            '<span class="sphotik-badge badge-sage" style="font-size: 0.68rem;">ডেলিভারি ফ্রি · ৳0</span>' +
          '</div>' +
          buyItems.map(function (item) {
            const b = item.book;
            return (
              '<div class="cart-item-row py-2">' +
                '<div class="cart-thumb">' + layout.renderBookCover(b, { size: 'xs' }) + '</div>' +
                '<div class="flex-grow-1 min-w-0">' +
                  '<div class="small fw-semibold text-truncate">' + layout.escapeHtml(b.title_bn) + '</div>' +
                  '<div class="small text-muted-ink">' + store.formatBDT(b.sale_price) + ' × ' + store.toBnDigits(item.qty) + '</div>' +
                '</div>' +
                '<span class="small fw-semibold text-brand flex-shrink-0">' + store.formatBDT(item.subtotal) + '</span>' +
              '</div>'
            );
          }).join('') +
        '</div>';
    }

    itemsEl.innerHTML = itemsHtml;

    const serviceFee = borrowBooks.length > 0 ? rules.SERVICE_FEE_BDT : 0;
    const courierFee = borrowBooks.length > 0
      ? (checkoutState.courierZone === 'dhaka_outside'
        ? rules.COURIER_DHAKA_OUTSIDE_BDT
        : rules.COURIER_DHAKA_INSIDE_BDT)
      : 0;
    const buySubtotal = buyItems.reduce(function (s, i) { return s + i.subtotal; }, 0);
    const total = serviceFee + courierFee + buySubtotal;

    breakdownEl.innerHTML =
      '<div class="d-flex flex-column gap-2 small">' +
        (borrowBooks.length > 0
          ? '<div class="d-flex justify-content-between"><span class="text-muted-ink">ধারের বই</span><span class="text-brand fw-medium">৳0</span></div>'
          : '') +
        (buyItems.length > 0
          ? '<div class="d-flex justify-content-between"><span class="text-muted-ink">নতুন বইয়ের মূল্য</span><span class="fw-medium">' + store.formatBDT(buySubtotal) + '</span></div>'
          : '') +
        (borrowBooks.length > 0 && serviceFee > 0
          ? '<div class="d-flex justify-content-between"><span class="text-muted-ink">Library Maintenance Fee</span><span class="fw-medium">' + store.formatBDT(serviceFee) + '</span></div>'
          : '') +
        (courierFee > 0
          ? '<div class="d-flex justify-content-between"><span class="text-muted-ink">কুরিয়ার চার্জ</span><span class="fw-medium">' + store.formatBDT(courierFee) + '</span></div>'
          : '') +
        '<div class="d-flex justify-content-between align-items-baseline pt-2 mt-1 border-top">' +
          '<span class="fw-semibold fs-6 text-ink">Total</span>' +
          '<span class="h4 mb-0 text-brand">' + store.formatBDT(total) + '</span>' +
        '</div>' +
      '</div>';
  }

  /* ------------------------------------------------------------------------
     4. Bind Controls & Order Submission
     ------------------------------------------------------------------------ */
  function bindControls(data, store, layout) {
    const toggleBtn = document.getElementById('toggleNewAddressBtn');
    const distSel = document.getElementById('newAddrDistrict');
    const form = document.getElementById('checkoutForm');

    const saveAddrNowBtn = document.getElementById('saveAddressNowBtn');
    const newAddrErrEl = document.getElementById('newAddrError');
    if (saveAddrNowBtn) {
      saveAddrNowBtn.addEventListener('click', function () {
        const phoneEl = document.getElementById('newAddrPhone');
        const areaEl = document.getElementById('newAddrArea');
        const lineEl = document.getElementById('newAddrLine');
        const phone = (phoneEl && phoneEl.value || '').trim();
        const district = (distSel && distSel.value || 'ঢাকা').trim();
        const area = (areaEl && areaEl.value || '').trim();
        const line = (lineEl && lineEl.value || '').trim();

        if (newAddrErrEl) {
          newAddrErrEl.textContent = '';
          newAddrErrEl.classList.add('d-none');
        }
        if (!phone || !area || !line) {
          if (newAddrErrEl) {
            newAddrErrEl.textContent = 'অনুগ্রহ করে ফোন নম্বর, থানা/এলাকা এবং বিস্তারিত ঠিকানা লিখুন।';
            newAddrErrEl.classList.remove('d-none');
          }
          return;
        }
        const res = store.addAddress({
          label_bn: area + ' (' + district + ')',
          division_bn: 'ঢাকা',
          district_bn: district,
          area_bn: area,
          address_line_bn: line,
          phone: phone
        });
        if (!res.ok) {
          if (newAddrErrEl) {
            newAddrErrEl.textContent = res.reason_bn || 'ঠিকানা যোগ করা যায়নি।';
            newAddrErrEl.classList.remove('d-none');
          }
          return;
        }
        checkoutState.useNewAddress = false;
        checkoutState.selectedAddressId = res.address.id;
        checkoutState.courierZone = district === 'ঢাকা' ? 'dhaka_inside' : 'dhaka_outside';
        if (areaEl) areaEl.value = '';
        if (lineEl) lineEl.value = '';
        renderAddresses(store, layout);
        syncCourierZoneUI();
        renderOrderSummary(data, store, layout);
        layout.showToast('নতুন ঠিকানা যোগ করা হয়েছে।', 'success');
      });
    }

    if (toggleBtn) {
      toggleBtn.addEventListener('click', function () {
        checkoutState.useNewAddress = !checkoutState.useNewAddress;
        if (checkoutState.useNewAddress && distSel) {
          checkoutState.courierZone = distSel.value === 'ঢাকা' ? 'dhaka_inside' : 'dhaka_outside';
          syncCourierZoneUI();
          renderOrderSummary(data, store, layout);
        }
        renderAddresses(store, layout);
      });
    }

    if (distSel) {
      distSel.addEventListener('change', function () {
        if (checkoutState.useNewAddress) {
          checkoutState.courierZone = distSel.value === 'ঢাকা' ? 'dhaka_inside' : 'dhaka_outside';
          syncCourierZoneUI();
          renderOrderSummary(data, store, layout);
        }
      });
    }

    document.querySelectorAll('input[name="courierZone"]').forEach(function (radio) {
      radio.addEventListener('change', function () {
        checkoutState.courierZone = radio.value;
        syncCourierZoneUI();
        renderOrderSummary(data, store, layout);
      });
    });

    document.querySelectorAll('input[name="paymentMethod"]').forEach(function (radio) {
      radio.addEventListener('change', function () {
        checkoutState.paymentMethod = radio.value;
        syncPaymentUI(data, layout);
      });
    });

    if (form) {
      form.addEventListener('submit', function (e) {
        e.preventDefault();
        const errEl = document.getElementById('checkoutError');
        if (errEl) errEl.classList.add('d-none');

        let deliverySummary = '';
        if (checkoutState.useNewAddress) {
          const divEl = document.getElementById('newAddrDivision');
          const division = divEl ? divEl.value : 'ঢাকা';
          const district = document.getElementById('newAddrDistrict').value;
          const area = (document.getElementById('newAddrArea').value || '').trim();
          const phone = (document.getElementById('newAddrPhone').value || '').trim();
          const line = (document.getElementById('newAddrLine').value || '').trim();
          const saveIt = document.getElementById('saveNewAddrCheck').checked;

          if (!area || !phone || !line) {
            showError(errEl, 'অনুগ্রহ করে থানা/এলাকা, বিস্তারিত ঠিকানা এবং ফোন নম্বর পূরণ করুন।');
            return;
          }
          deliverySummary = line + ', ' + area + ', ' + district + ' (' + phone + ')';
          if (saveIt && (store.getState().addresses || []).length < 3) {
            store.addAddress({
              label_bn: area + ' (' + district + ')',
              division_bn: division,
              district_bn: district,
              area_bn: area,
              address_line_bn: line,
              phone: phone
            });
          }
        } else {
          const addr = (store.getState().addresses || []).find(function (a) {
            return a.id === checkoutState.selectedAddressId;
          });
          if (!addr) {
            showError(errEl, 'অনুগ্রহ করে একটি ডেলিভারি ঠিকানা নির্বাচন করুন।');
            return;
          }
          deliverySummary = addr.address_line_bn + ', ' + addr.area_bn + ', ' + addr.district_bn + ' (' + addr.phone + ')';
        }

        let paymentLabel = 'ক্যাশ অন ডেলিভারি';
        if (checkoutState.paymentMethod === 'mfs') {
          const trx = (document.getElementById('checkoutMfsTrx').value || '').trim();
          if (!trx) {
            showError(errEl, 'অগ্রিম মোবাইল ব্যাংকিংয়ের জন্য Transaction ID লিখুন।');
            return;
          }
          const list = checkoutState.paymentMethods || [];
          const mfsObj = list.find(function (m) {
            return m.id === checkoutState.selectedMfsId;
          }) || list[0];
          paymentLabel = 'অগ্রিম ' + (mfsObj ? mfsObj.name_bn : 'মোবাইল ব্যাংকিং') + ' (TrxID: ' + trx.toUpperCase() + ')';
        }

        const result = store.placeOrder({
          courier_zone: checkoutState.courierZone,
          payment_method_bn: paymentLabel,
          delivery_address_bn: deliverySummary
        });

        if (!result.ok) {
          showError(errEl, result.reason_bn || 'অর্ডার সম্পন্ন করা যায়নি।');
          return;
        }

        checkoutState.orderConfirmed = true;
        renderConfirmationReceipt(result, deliverySummary, paymentLabel, store, layout);
        layout.showToast('আপনার অর্ডারটি নিশ্চিত হয়েছে!', 'success');
        window.scrollTo({ top: 0, behavior: 'smooth' });
      });
    }
  }

  function renderConfirmationReceipt(res, deliverySummary, paymentLabel, store, layout) {
    const receiptEl = document.getElementById('checkoutReceiptSection');
    const formEl = document.getElementById('checkoutForm');
    if (!receiptEl) return;

    if (formEl) formEl.classList.add('d-none');

    receiptEl.innerHTML =
      '<div class="sphotik-card p-4 p-md-5 mx-auto" style="max-width: 680px;">' +
        '<div class="mb-4 pb-3 border-bottom">' +
          '<span class="sphotik-badge badge-sage mb-2"><i class="bi bi-check2-circle" aria-hidden="true"></i> অর্ডার নিশ্চিত হয়েছে</span>' +
          '<h2 class="h3 mb-1">ধন্যবাদ! আপনার অর্ডার গৃহীত হয়েছে</h2>' +
          '<div class="small text-muted-ink">অর্ডার নম্বর: <strong class="text-ink">' + layout.escapeHtml(res.order_id) + '</strong></div>' +
        '</div>' +

        '<table class="book-meta-table mb-4">' +
          '<tbody>' +
            '<tr><th>ডেলিভারি ঠিকানা</th><td>' + layout.escapeHtml(deliverySummary) + '</td></tr>' +
            '<tr><th>পেমেন্ট মাধ্যম</th><td>' + layout.escapeHtml(paymentLabel) + '</td></tr>' +
            (res.service_fee_bdt > 0 ? '<tr><th>লাইব্রেরি মেইনটেন্যান্স ফি</th><td>' + store.formatBDT(res.service_fee_bdt) + '</td></tr>' : '') +
            '<tr><th>কুরিয়ার চার্জ (যাওয়া-আসা)</th><td>' + store.formatBDT(res.courier_fee_bdt) + '</td></tr>' +
            (res.buy_subtotal_bdt > 0
              ? '<tr><th>নতুন বইয়ের মূল্য</th><td>' + store.formatBDT(res.buy_subtotal_bdt) + ' (অতিরিক্ত ডেলিভারি ৳0)</td></tr>'
              : '') +
            '<tr><th>সর্বমোট প্রদেয়</th><td class="text-brand fw-semibold fs-5">' + store.formatBDT(res.total_payable_bdt) + '</td></tr>' +
          '</tbody>' +
        '</table>' +

        '<div class="sphotik-notice small mb-4">' +
          'আপনার বইগুলো কুরিয়ারে পাঠানোর প্রস্তুতি শুরু হয়েছে। প্রোফাইল থেকে যেকোনো সময় অর্ডারের অগ্রগতি ও ফেরত পিকআপ অনুরোধ করতে পারবেন।' +
        '</div>' +

        '<div class="d-flex flex-wrap gap-2">' +
          '<a href="profile.html" class="btn btn-sphotik btn-pill px-4">আমার প্রোফাইলে দেখুন</a>' +
          '<a href="catalog.html" class="btn btn-sphotik-outline btn-pill">লাইব্রেরিতে ফিরে যান</a>' +
        '</div>' +
      '</div>';

    receiptEl.classList.remove('d-none');
  }

  function showError(el, msg) {
    if (!el) return;
    el.textContent = msg;
    el.classList.remove('d-none');
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initCheckoutPage);
  } else {
    initCheckoutPage();
  }
})();
