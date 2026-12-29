/* ==========================================================================
   SPHOTIK (স্ফটিক) — Homepage Controller (index.html)
   Renders hero 3-book editorial showcase, category strip, featured 8 books,
   and live donor count on the quiet dual-action band.
   ========================================================================== */

(function () {
  'use strict';

  const HERO_BOOK_IDS = [1, 2, 9];
  const FEATURED_BOOK_IDS = [1, 2, 3, 4, 5, 9, 12, 17];

  function initHomePage() {
    const data = window.SphotikData;
    const store = window.SphotikStore;
    const layout = window.SphotikLayout;
    if (!data || !store || !layout) return;

    renderHeroShowcase(data, store, layout);
    renderCategoryStrip(data, layout);
    renderFeaturedBooks(data, store, layout);
    renderCatalogCountAndDonorSummary(data, store);
  }

  /* ------------------------------------------------------------------------
     1. Hero 3-Book Editorial Showcase
     ------------------------------------------------------------------------ */
  function renderHeroShowcase(data, store, layout) {
    const gridEl = document.getElementById('heroBooksGrid');
    const captionEl = document.getElementById('heroBookCaption');
    if (!gridEl || !captionEl) return;

    const books = HERO_BOOK_IDS
      .map(function (id) {
        return data.BOOKS.find(function (b) { return b.id === id; });
      })
      .filter(Boolean);

    if (books.length === 0) return;

    let activeIndex = 0;

    function updateCaption(book) {
      captionEl.innerHTML =
        '<div class="d-flex align-items-center justify-content-between gap-3">' +
          '<div class="min-w-0">' +
            '<div class="small" style="color: rgba(255,255,255,0.68);">' +
              layout.escapeHtml(book.category_bn) + ' · ' + store.formatBDT(book.mrp) +
            '</div>' +
            '<div class="font-serif-bn fw-semibold text-white text-truncate">' +
              layout.escapeHtml(book.title_bn) +
            '</div>' +
            '<div class="small text-truncate" style="color: rgba(255,255,255,0.82);">' +
              layout.escapeHtml(book.author_bn) +
            '</div>' +
          '</div>' +
          '<a href="book.html?id=' + encodeURIComponent(book.id) + '" class="btn btn-paper-outline btn-sm btn-pill flex-shrink-0">' +
            'বইটি দেখুন <i class="bi bi-arrow-right-short" aria-hidden="true"></i>' +
          '</a>' +
        '</div>';
    }

    function renderGrid() {
      gridEl.innerHTML = books.map(function (book, idx) {
        const isActive = idx === activeIndex;
        return (
          '<button type="button" class="hero-book-pick ' + (isActive ? 'is-active' : '') + '" data-hero-idx="' + idx + '" aria-label="' + layout.escapeHtml(book.title_bn) + '">' +
            '<div class="book-cover-frame border-0 rounded-0">' +
              layout.renderBookCover(book, { size: 'sm' }) +
            '</div>' +
          '</button>'
        );
      }).join('');

      gridEl.querySelectorAll('[data-hero-idx]').forEach(function (btn) {
        btn.addEventListener('click', function () {
          activeIndex = Number(btn.getAttribute('data-hero-idx'));
          renderGrid();
          updateCaption(books[activeIndex]);
        });
      });
    }

    renderGrid();
    updateCaption(books[activeIndex]);
  }

  /* ------------------------------------------------------------------------
     2. Single-Row Horizontal Scrollable Category Pills
     ------------------------------------------------------------------------ */
  function renderCategoryStrip(data, layout) {
    const stripEl = document.getElementById('homeCategoryStrip');
    if (!stripEl) return;

    const allPill =
      '<a href="catalog.html" class="sphotik-category-pill is-primary">সব বই</a>';

    const catPills = data.CATEGORIES.map(function (cat) {
      return (
        '<a href="catalog.html?category=' + encodeURIComponent(cat.slug) + '" class="sphotik-category-pill">' +
          layout.escapeHtml(cat.name_bn) +
        '</a>'
      );
    }).join('');

    stripEl.innerHTML = allPill + catPills;
  }

  /* ------------------------------------------------------------------------
     3. Featured Books Grid (8 Books — 4-col desktop / 2-col mobile)
     ------------------------------------------------------------------------ */
  function renderFeaturedBooks(data, store, layout) {
    const gridEl = document.getElementById('featuredBooksGrid');
    if (!gridEl) return;

    const books = FEATURED_BOOK_IDS
      .map(function (id) {
        return data.BOOKS.find(function (b) { return b.id === id; });
      })
      .filter(Boolean);

    const borrowIds = new Set((store.getState().borrowCart || []).map(function (i) { return i.bookId; }));

    gridEl.innerHTML = books.map(function (book) {
      const avail = book.available_copies > 0;
      const inCart = borrowIds.has(book.id);
      const actionBtn = !avail
        ? '<button type="button" class="btn btn-ghost btn-sm w-100" disabled>সব কপি ধারে আছে</button>'
        : (inCart
            ? '<button type="button" class="btn btn-sphotik btn-sm w-100" data-card-borrow-id="' + book.id + '" data-in-borrow-cart="1"><i class="bi bi-check2" aria-hidden="true"></i> ব্যাগে যোগ হয়েছে</button>'
            : '<button type="button" class="btn btn-sphotik-outline btn-sm w-100" data-card-borrow-id="' + book.id + '" data-in-borrow-cart="0"><i class="bi bi-bag-plus" aria-hidden="true"></i> ধার নিন</button>');

      return (
        '<div class="col">' +
          '<article class="book-card">' +
            '<div class="book-card-link">' +
              '<a href="book.html?id=' + encodeURIComponent(book.id) + '" class="text-decoration-none text-reset">' +
                '<div class="book-cover-frame mb-3">' +
                  layout.renderBookCover(book, { size: 'md' }) +
                '</div>' +
                '<h3 class="book-card-title">' + layout.escapeHtml(book.title_bn) + '</h3>' +
              '</a>' +
              '<div class="book-card-author">' +
                '<a href="catalog.html?author=' + encodeURIComponent(book.author_bn) + '" class="text-muted-ink text-decoration-none">' + layout.escapeHtml(book.author_bn) + '</a>' +
              '</div>' +
              '<div class="mt-auto pt-2 border-top">' +
                '<a href="book.html?id=' + encodeURIComponent(book.id) + '" class="text-decoration-none text-reset d-block">' +
                  '<div class="d-flex justify-content-between align-items-center gap-2">' +
                    '<span class="fw-semibold small text-ink">' + store.formatBDT(book.mrp) + '</span>' +
                    '<span class="small ' + (avail ? 'text-brand' : '') + '" style="' + (avail ? '' : 'color: var(--amber-text);') + '">' +
                      '<span class="status-dot ' + (avail ? 'status-dot-available' : 'status-dot-loaned') + ' me-1"></span>' +
                      (avail ? store.toBnDigits(book.available_copies) + 'টি কপি অ্যাভেইলেবল' : 'সব কপি ধারে আছে') +
                    '</span>' +
                  '</div>' +
                '</a>' +
                '<div class="mt-2">' + actionBtn + '</div>' +
              '</div>' +
            '</div>' +
          '</article>' +
        '</div>'
      );
    }).join('');

    gridEl.querySelectorAll('[data-card-borrow-id]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        if (btn.getAttribute('data-in-borrow-cart') === '1') {
          const oc = document.getElementById('sphotikCartOffcanvas');
          if (oc && window.bootstrap && window.bootstrap.Offcanvas) {
            window.bootstrap.Offcanvas.getOrCreateInstance(oc).show();
          }
          return;
        }
        const res = store.addToBorrowCart(Number(btn.getAttribute('data-card-borrow-id')));
        layout.showToast(res.reason_bn, res.ok ? 'success' : 'warning');
        if (res.ok) renderFeaturedBooks(data, store, layout);
      });
    });
  }

  /* ------------------------------------------------------------------------
     4. Dynamic Counts on Featured Header & Dual-Action Strip
     ------------------------------------------------------------------------ */
  function renderCatalogCountAndDonorSummary(data, store) {
    const allBooksCountEl = document.getElementById('homeAllBooksCount');
    if (allBooksCountEl) {
      allBooksCountEl.textContent = 'সব ' + store.toBnDigits(data.BOOKS.length) + 'টি বই দেখুন';
    }

    const donorMetaEl = document.getElementById('homeDonorSummary');
    if (donorMetaEl) {
      const donorCount = data.DONORS.length;
      const donatedBooksTotal = data.DONORS.reduce(function (sum, d) {
        return sum + d.total_books;
      }, 0);
      donorMetaEl.textContent =
        'এখন পর্যন্ত ' + store.toBnDigits(donorCount) + ' জন দাতা মোট ' +
        store.toBnDigits(donatedBooksTotal) + 'টি বই স্ফটিক পাঠাগারে যুক্ত করেছেন।';
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initHomePage);
  } else {
    initHomePage();
  }
})();
