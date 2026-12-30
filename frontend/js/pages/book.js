/* ==========================================================================
   SPHOTIK (স্ফটিক) — Book Detail Controller (book.html)
   Editorial 2-column layout with Save/Bookmark toggle, metadata table,
   Borrow + Buy-New-Copy action cards, synopsis, and 4 related books.
   ========================================================================== */

(function () {
  'use strict';

  let currentBook = null;

  function initBookPage() {
    const data = window.SphotikData;
    const store = window.SphotikStore;
    const layout = window.SphotikLayout;
    if (!data || !store || !layout) return;

    currentBook = resolveBook(data);
    renderPage(data, store, layout);

    store.subscribe(function () {
      if (currentBook) {
        renderActionBoxes(currentBook, store, layout);
        updateSaveButton(currentBook, store);
      }
    });

    document.addEventListener('sphotik:persona-change', function () {
      if (currentBook) {
        renderActionBoxes(currentBook, store, layout);
        updateSaveButton(currentBook, store);
      }
    });
  }

  function resolveBook(data) {
    const params = new URLSearchParams(window.location.search);
    const idParam = params.get('id');
    const slugParam = params.get('slug');

    if (idParam) {
      const numId = Number(idParam);
      return data.BOOKS.find(function (b) { return b.id === numId; }) || null;
    }
    if (slugParam) {
      return data.BOOKS.find(function (b) { return b.slug === slugParam; }) || null;
    }
    // Default to first featured book when opened directly without query param
    return data.BOOKS[0] || null;
  }

  function renderPage(data, store, layout) {
    const detailEl = document.getElementById('bookDetailContainer');
    const crumbEl = document.getElementById('bookBreadcrumb');
    if (!detailEl) return;

    if (!currentBook) {
      detailEl.innerHTML =
        '<div class="sphotik-card p-5 text-center">' +
        '<i class="bi bi-journal-x fs-2 text-muted-ink d-block mb-2" aria-hidden="true"></i>' +
        '<h1 class="h4 mb-2">বইটি খুঁজে পাওয়া যায়নি</h1>' +
        '<p class="small text-muted-ink mb-4">আপনি যে বইটি খুঁজছেন তা এই মুহূর্তে তালিকায় নেই।</p>' +
        '<a href="catalog.html" class="btn btn-sphotik btn-sm">লাইব্রেরিতে ফিরে যান</a>' +
        '</div>';
      return;
    }

    const book = currentBook;
    document.title = book.title_bn + ' — SPHOTIK';

    if (crumbEl) {
      crumbEl.innerHTML =
        '<li class="breadcrumb-item"><a href="index.html">হোম</a></li>' +
        '<li class="breadcrumb-item"><a href="catalog.html">লাইব্রেরি</a></li>' +
        '<li class="breadcrumb-item"><a href="catalog.html?category=' + encodeURIComponent(book.category_slug) + '">' +
        layout.escapeHtml(book.category_bn) +
        '</a></li>' +
        '<li class="breadcrumb-item active text-ink" aria-current="page">' + layout.escapeHtml(book.title_bn) + '</li>';
    }

    const avail = book.available_copies > 0;
    const availText = avail
      ? '<span class="d-inline-flex flex-wrap align-items-center gap-1"><span class="text-brand"><span class="status-dot status-dot-available me-1"></span>' + store.toBnDigits(book.available_copies) + ' টি কপি আছে</span><span class="text-muted-ink small">· শুধু ধার নিয়ে পড়ার জন্য</span></span>'
      : '<span class="d-inline-flex flex-wrap align-items-center gap-1"><span style="color: var(--amber-text);"><span class="status-dot status-dot-loaned me-1"></span>সব ধারে আছে</span><span class="text-muted-ink small">· ফেরত এলেই ধার নেওয়া যাবে</span></span>';
    const newCopyText = book.can_buy_new
      ? '<span class="d-inline-flex flex-wrap align-items-center gap-1"><span class="text-brand"><span class="status-dot status-dot-available me-1"></span>অর্ডার করা যাবে</span><span class="text-muted-ink small">· একদম ফ্রেশ কপি পাঠানো হবে</span></span>'
      : '<span class="text-muted-ink">বর্তমানে নেই</span>';

    const summaryRaw = String(book.summary_bn || '').trim();
    const summaryWords = summaryRaw ? summaryRaw.split(/\s+/) : [];
    const isLongSummary = summaryWords.length > 25 || summaryRaw.length > 160;
    const summaryPreviewHtml = isLongSummary
      ? '<p class="text-muted-ink mb-2">' + layout.escapeHtml(summaryWords.slice(0, 25).join(' ')) + '…</p>' +
        '<button type="button" class="btn btn-link p-0 small fw-semibold text-brand text-decoration-none d-inline-flex align-items-center gap-1" data-bs-toggle="modal" data-bs-target="#bookSummaryModal">' +
        '<span>আরও পড়ুন</span><i class="bi bi-arrow-up-right" aria-hidden="true"></i>' +
        '</button>'
      : '<p class="text-muted-ink mb-0">' + layout.escapeHtml(summaryRaw || 'এই বইটির সংক্ষিপ্ত বিবরণ শীঘ্রই যুক্ত করা হবে।') + '</p>';

    const summaryModalHtml = isLongSummary
      ? '<div class="modal fade" id="bookSummaryModal" tabindex="-1" aria-labelledby="bookSummaryModalLabel" aria-hidden="true">' +
        '<div class="modal-dialog modal-dialog-centered modal-dialog-scrollable modal-lg">' +
        '<div class="modal-content">' +
        '<div class="modal-header border-bottom">' +
        '<div>' +
        '<p class="eyebrow-label mb-1">বইটি সম্পর্কে</p>' +
        '<h2 class="modal-title h5 mb-0" id="bookSummaryModalLabel">' + layout.escapeHtml(book.title_bn) + '</h2>' +
        '<div class="small text-muted-ink mt-1">' + layout.escapeHtml(book.author_bn) + '</div>' +
        '</div>' +
        '<button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="বন্ধ করুন"></button>' +
        '</div>' +
        '<div class="modal-body text-ink" style="line-height: 1.85; white-space: pre-line;">' + layout.escapeHtml(summaryRaw) + '</div>' +
        '<div class="modal-footer border-top">' +
        '<button type="button" class="btn btn-ghost btn-sm btn-pill px-3" data-bs-dismiss="modal">বন্ধ করুন</button>' +
        '</div>' +
        '</div>' +
        '</div>' +
        '</div>'
      : '';

    detailEl.innerHTML =
      '<div class="row g-4 g-lg-5 align-items-start">' +
      '<!-- Left: Large Book Cover & Quiet Save Button -->' +
      '<div class="col-md-5 col-lg-4">' +
      '<div class="book-detail-cover-stage">' +
      '<div class="book-cover-frame book-cover-lg mb-3">' +
      layout.renderBookCover(book, { size: 'md' }) +
      '</div>' +
      '<button type="button" id="saveBookBtn" class="btn btn-ghost w-100 book-save-btn"></button>' +
      '</div>' +
      '</div>' +

      '<!-- Right: Book Info, Metadata, Borrow + Buy-New Action Boxes & Synopsis -->' +
      '<div class="col-md-7 col-lg-8">' +
      '<div class="mb-2">' +
      '<a href="catalog.html?category=' + encodeURIComponent(book.category_slug) + '" class="sphotik-badge badge-neutral text-decoration-none">' +
      layout.escapeHtml(book.category_bn) +
      '</a>' +
      '</div>' +
      '<h1 class="h2 mb-1">' + layout.escapeHtml(book.title_bn) + '</h1>' +
      '<p class="text-muted-ink mb-4">' +
      '<a href="catalog.html?author=' + encodeURIComponent(book.author_bn) + '" class="text-brand text-decoration-none fw-medium">' +
      layout.escapeHtml(book.author_bn) +
      '</a>' +
      '</p>' +

      '<!-- Unified Borrow + Buy-New Action Boxes -->' +
      '<div id="bookActionBoxes" class="row g-3 mb-4"></div>' +

      '<!-- Concise Metadata Table -->' +
      '<div class="sphotik-card px-3 py-2 mb-4">' +
      '<table class="book-meta-table">' +
      '<tbody>' +
      '<tr><th>প্রকাশনী</th><td>' +
      (book.publisher_bn
        ? '<a href="catalog.html?publisher=' + encodeURIComponent(book.publisher_bn) + '" class="text-brand fw-medium text-decoration-underline">' + layout.escapeHtml(book.publisher_bn) + '</a>'
        : '—') +
      '</td></tr>' +
      '<tr><th>পৃষ্ঠা সংখ্যা</th><td>' + store.toBnDigits(book.pages) + ' পৃষ্ঠা</td></tr>' +
      '<tr><th>প্রকাশকাল</th><td>' + store.toBnDigits(book.year) + '</td></tr>' +
      '<tr><th>ভাষা</th><td>' + layout.escapeHtml(book.language_bn) + '</td></tr>' +
      '<tr><th>প্রকৃত মূল্য</th><td>' + store.formatBDT(book.mrp) + '</td></tr>' +
      '<tr><th>লাইব্রেরি কপি</th><td>' + availText + '</td></tr>' +
      '<tr id="newCopyMetaRow"><th>নতুন কপি</th><td>' + newCopyText + '</td></tr>' +
      '</tbody>' +
      '</table>' +
      '</div>' +

      '<!-- Synopsis -->' +
      '<div class="pt-3 border-top">' +
      '<h2 class="h5 mb-2">বইটি সম্পর্কে</h2>' +
      summaryPreviewHtml +
      '</div>' +
      '</div>' +
      '</div>' +
      summaryModalHtml;

    const saveBtn = document.getElementById('saveBookBtn');
    if (saveBtn) {
      saveBtn.addEventListener('click', function () {
        const nowSaved = store.toggleSavedBook(book.id);
        layout.showToast(
          nowSaved ? 'বইটি সংরক্ষিত তালিকায় যুক্ত হয়েছে।' : 'বইটি সংরক্ষিত তালিকা থেকে সরানো হয়েছে।',
          nowSaved ? 'success' : 'info'
        );
      });
    }

    updateSaveButton(book, store);
    renderActionBoxes(book, store, layout);
    fetchFeatureFlags(function () {
      renderActionBoxes(book, store, layout);
    });
    renderRelatedBooks(book, data, store, layout);
  }

  function updateSaveButton(book, store) {
    const saveBtn = document.getElementById('saveBookBtn');
    if (!saveBtn) return;
    const saved = store.isBookSaved(book.id);
    saveBtn.innerHTML = saved
      ? '<i class="bi bi-bookmark-fill text-brand" aria-hidden="true"></i><span>সংরক্ষিত আছে</span>'
      : '<i class="bi bi-bookmark" aria-hidden="true"></i><span>সংরক্ষণ করুন</span>';
  }

  let bookPurchaseEnabled = true;

  function fetchFeatureFlags(onReady) {
    const apiUrl = (window.SPHOTIK_API_BASE
      ? window.SPHOTIK_API_BASE.replace(/\/$/, '') + '/api/courier-fees/'
      : (window.location.port === '8000' ? '/api/courier-fees/' : 'http://127.0.0.1:8000/api/courier-fees/'));
    fetch(apiUrl)
      .then(function (r) { return r.json(); })
      .then(function (payload) {
        if (payload && payload.courier_fees && typeof payload.courier_fees.book_purchase_enabled === 'boolean') {
          bookPurchaseEnabled = payload.courier_fees.book_purchase_enabled;
          if (typeof onReady === 'function') onReady();
        }
      })
      .catch(function () { });
  }

  function renderActionBoxes(book, store, layout) {
    const container = document.getElementById('bookActionBoxes');
    if (!container) return;

    const isActive = store.isActiveMember();
    const avail = book.available_copies > 0;
    const inBorrowCart = store.getState().borrowCart.some(function (i) {
      return i.bookId === book.id;
    });

    const canShowBuy = Boolean(book.can_buy_new && bookPurchaseEnabled);
    const newCopyRow = document.getElementById('newCopyMetaRow');
    if (newCopyRow) newCopyRow.classList.toggle('d-none', !bookPurchaseEnabled);

    /* ---- Minimal Dual-Action Strip (Option 1) ---- */
    let borrowBtnHtml = '';
    if (!avail) {
      borrowBtnHtml =
        '<button type="button" class="btn btn-ghost book-cta-btn" disabled>সব কপি ধারে আছে</button>';
    } else if (inBorrowCart) {
      borrowBtnHtml =
        '<button type="button" class="btn btn-sphotik book-cta-btn" data-bs-toggle="offcanvas" data-bs-target="#sphotikCartOffcanvas">' +
        '<i class="bi bi-check2" aria-hidden="true"></i> ব্যাগে যোগ হয়েছে' +
        '</button>';
    } else if (isActive) {
      borrowBtnHtml =
        '<button type="button" id="addToBorrowBtn" class="btn btn-sphotik book-cta-btn">' +
        '<i class="bi bi-bag-plus" aria-hidden="true"></i> ধার নিয়ে পড়ুন · ৳0' +
        '</button>';
    } else {
      borrowBtnHtml =
        '<a href="membership.html" class="btn btn-sphotik book-cta-btn">' +
        '<i class="bi bi-bag-plus" aria-hidden="true"></i> ধার নিয়ে পড়ুন · ৳0' +
        '</a>';
    }

    const buyCornerBadge = book.sale_discount_percent > 0
      ? '<span class="book-cta-corner-badge">' + store.toBnDigits(book.sale_discount_percent) + '% ছাড়</span>'
      : '';
    const buyMrpStrike = book.sale_discount_percent > 0
      ? '<span class="book-cta-mrp">' + store.formatBDT(book.mrp) + '</span>'
      : '';

    let buyBtnHtml = '';
    if (canShowBuy) {
      const existingBuy = (store.getState().buyCart || []).find(function (i) {
        return i.bookId === book.id;
      });
      if (existingBuy) {
        const qtyNote = existingBuy.qty > 1 ? ' (' + store.toBnDigits(existingBuy.qty) + 'টি)' : '';
        buyBtnHtml =
          '<button type="button" class="btn btn-sphotik book-cta-btn" data-bs-toggle="offcanvas" data-bs-target="#sphotikCartOffcanvas">' +
          '<i class="bi bi-check2" aria-hidden="true"></i> কার্টে যোগ হয়েছে' + qtyNote +
          '</button>';
      } else {
        buyBtnHtml =
          '<button type="button" id="addToBuyBtn" class="btn btn-sphotik-outline book-cta-btn" aria-label="নতুন কপি কিনুন">' +
          buyCornerBadge +
          '<i class="bi bi-cart-plus" aria-hidden="true"></i> ' +
          '<span>নতুন কপি কিনুন · <strong>' + store.formatBDT(book.sale_price) + '</strong></span>' +
          buyMrpStrike +
          '</button>';
      }
    }

    const metaLineHtml = canShowBuy
      ? 'লাইব্রেরি সদস্যরা বই ধার নেওয়ার পাশাপাশি নতুন কপি কিনলে একসাথেই পাঠানো হবে, অতিরিক্ত ডেলিভারি চার্জ ৳0।'
      : '30 দিন মেয়াদ · নবায়নযোগ্য';

    container.className = 'book-minimal-actions mb-4';
    container.innerHTML =
      '<div class="book-cta-row ' + (canShowBuy ? '' : 'is-single') + ' mb-2">' +
      borrowBtnHtml +
      buyBtnHtml +
      '</div>' +
      '<div class="small text-muted-ink">' +
      metaLineHtml +
      '</div>';

    const borrowBtn = document.getElementById('addToBorrowBtn');
    if (borrowBtn) {
      borrowBtn.addEventListener('click', function () {
        const res = store.addToBorrowCart(book.id);
        layout.showToast(res.reason_bn, res.ok ? 'success' : 'warning');
      });
    }

    const buyBtn = document.getElementById('addToBuyBtn');
    if (buyBtn) {
      buyBtn.addEventListener('click', function () {
        const res = store.addToBuyCart(book.id, 1);
        layout.showToast(res.reason_bn, res.ok ? 'success' : 'warning');
      });
    }
  }

  function renderRelatedBooks(book, data, store, layout) {
    const sectionEl = document.getElementById('relatedBooksSection');
    const gridEl = document.getElementById('relatedBooksGrid');
    const moreLink = document.getElementById('relatedMoreLink');
    if (!sectionEl || !gridEl) return;

    const sameCategory = data.BOOKS.filter(function (b) {
      return b.id !== book.id && b.category_slug === book.category_slug;
    });
    const others = data.BOOKS.filter(function (b) {
      return b.id !== book.id && b.category_slug !== book.category_slug;
    });

    const related = sameCategory.concat(others).slice(0, 4);
    if (related.length === 0) return;

    if (moreLink) {
      moreLink.href = 'catalog.html?category=' + encodeURIComponent(book.category_slug);
    }

    gridEl.innerHTML = related.map(function (b) {
      const avail = b.available_copies > 0;
      return (
        '<div class="col">' +
        '<article class="book-card">' +
        '<a href="book.html?id=' + encodeURIComponent(b.id) + '" class="book-card-link">' +
        '<div class="book-cover-frame mb-3">' +
        layout.renderBookCover(b, { size: 'md' }) +
        '</div>' +
        '<h3 class="book-card-title">' + layout.escapeHtml(b.title_bn) + '</h3>' +
        '<div class="book-card-author">' + layout.escapeHtml(b.author_bn) + '</div>' +
        '<div class="mt-auto pt-2 border-top d-flex justify-content-between align-items-center gap-2">' +
        '<span class="fw-semibold small text-ink">' + store.formatBDT(b.mrp) + '</span>' +
        '<span class="small ' + (avail ? 'text-brand' : '') + '" style="' + (avail ? '' : 'color: var(--amber-text);') + '">' +
        '<span class="status-dot ' + (avail ? 'status-dot-available' : 'status-dot-loaned') + ' me-1"></span>' +
        (avail ? 'পাওয়া যাবে' : 'ধারে আছে') +
        '</span>' +
        '</div>' +
        '</a>' +
        '</article>' +
        '</div>'
      );
    }).join('');

    sectionEl.classList.remove('d-none');
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initBookPage);
  } else {
    initBookPage();
  }
})();
