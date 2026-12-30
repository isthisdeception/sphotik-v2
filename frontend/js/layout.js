/* ==========================================================================
   SPHOTIK (স্ফটিক) — Shared Layout Shell
   Injects the signature SPHOTIK masthead, live Bangla/Banglish/English search,
   centered navigation bar, mobile menu offcanvas, cart offcanvas mount,
   minimal editorial footer, preview-mode switcher, and Bootstrap Toast helper.

   Django Phase 2 Integration Guide:
   - #app-header -> replace with {% include "partials/header.html" %} inside base.html
   - #app-footer -> replace with {% include "partials/footer.html" %} inside base.html
   - #sphotikCartOffcanvas -> include partial backed by Django session/cart API
   - js/mock-data.js & js/store.js -> swap with Django template context ({{ books }},
     {{ categories }}, {{ donors }}, {{ user }}) and DRF/Django POST endpoints while
     keeping the exact same HTML structure, Bootstrap 5.3 markup, and sphotik.css.
   ========================================================================== */

(function (global) {
  'use strict';

  function getData() {
    return global.SphotikData;
  }

  function getStore() {
    return global.SphotikStore;
  }

  function escapeHtml(str) {
    return String(str === null || str === undefined ? '' : str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function getCurrentPageFile() {
    if (typeof window === 'undefined' || !window.location) return 'index.html';
    const path = window.location.pathname || '';
    const file = path.split('/').pop();
    return file || 'index.html';
  }

  /* ------------------------------------------------------------------------
     Reusable Minimal Book Cover Markup Helper
     ------------------------------------------------------------------------ */
  function renderBookCover(book, opts) {
    const options = opts || {};
    const size = options.size || 'md'; // 'xs' | 'sm' | 'md'
    const palette = escapeHtml(book.cover_palette || 'cover-forest');
    const title = escapeHtml(book.title_bn || '');
    const author = escapeHtml(book.author_bn || '');
    const category = escapeHtml(book.category_bn || '');

    if (book.cover_image) {
      return '<img src="' + escapeHtml(book.cover_image) + '" alt="' + title + '" loading="lazy">';
    }

    if (size === 'xs') {
      return (
        '<div class="book-cover-art book-cover-art-sm ' + palette + '" style="padding: 4px 3px 4px 5px;">' +
          '<div style="font-family: var(--font-serif-bn); font-size: 7px; line-height: 1.25; font-weight: 600; overflow: hidden; display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; position: relative; z-index: 1;">' +
            title +
          '</div>' +
        '</div>'
      );
    }

    if (size === 'sm') {
      return (
        '<div class="book-cover-art book-cover-art-sm ' + palette + '">' +
          '<div>' +
            '<div class="book-cover-title" style="font-size: 0.85rem; margin-top: 0;">' + title + '</div>' +
            '<div class="book-cover-divider" style="margin: 0.35rem 0;"></div>' +
            '<div class="book-cover-author" style="font-size: 0.72rem;">' + author + '</div>' +
          '</div>' +
          '<div class="book-cover-imprint" style="font-size: 0.55rem;">SPHOTIK</div>' +
        '</div>'
      );
    }

    return (
      '<div class="book-cover-art ' + palette + '">' +
        '<div>' +
          (category ? '<div class="book-cover-category">' + category + '</div>' : '') +
          '<div class="book-cover-title">' + title + '</div>' +
          '<div class="book-cover-divider"></div>' +
          '<div class="book-cover-author">' + author + '</div>' +
        '</div>' +
        '<div class="book-cover-imprint">SPHOTIK</div>' +
      '</div>'
    );
  }

  /* ------------------------------------------------------------------------
     Lightweight Editorial Bootstrap Toast Helper
     ------------------------------------------------------------------------ */
  function ensureToastContainer() {
    let container = document.getElementById('sphotikToastContainer');
    if (!container) {
      container = document.createElement('div');
      container.id = 'sphotikToastContainer';
      container.className = 'toast-container sphotik-toast-container';
      container.setAttribute('aria-live', 'polite');
      container.setAttribute('aria-atomic', 'true');
      document.body.appendChild(container);
    }
    return container;
  }

  function showToast(messageBn, type) {
    if (typeof document === 'undefined') return;
    const container = ensureToastContainer();
    const kind = type || 'info';
    let variantClass = '';
    let iconClass = 'bi-info-circle';

    if (kind === 'success') {
      variantClass = 'sphotik-toast-success';
      iconClass = 'bi-check2-circle';
    } else if (kind === 'warning') {
      variantClass = 'sphotik-toast-warning';
      iconClass = 'bi-exclamation-circle';
    } else if (kind === 'error' || kind === 'danger') {
      variantClass = 'sphotik-toast-error';
      iconClass = 'bi-x-circle';
    }

    const toastEl = document.createElement('div');
    toastEl.className = 'toast sphotik-toast ' + variantClass;
    toastEl.setAttribute('role', 'status');
    toastEl.innerHTML =
      '<div class="d-flex align-items-start justify-content-between gap-2 px-3 py-2">' +
        '<div class="d-flex align-items-start gap-2 py-1">' +
          '<i class="bi ' + iconClass + ' mt-1 flex-shrink-0" aria-hidden="true"></i>' +
          '<span>' + escapeHtml(messageBn) + '</span>' +
        '</div>' +
        '<button type="button" class="btn-close btn-sm mt-1 flex-shrink-0" data-bs-dismiss="toast" aria-label="বন্ধ করুন"></button>' +
      '</div>';

    container.appendChild(toastEl);

    if (global.bootstrap && global.bootstrap.Toast) {
      const instance = new global.bootstrap.Toast(toastEl, { delay: 3200 });
      toastEl.addEventListener('hidden.bs.toast', function () {
        toastEl.remove();
      });
      instance.show();
    } else {
      toastEl.classList.add('show');
      setTimeout(function () {
        toastEl.remove();
      }, 3200);
    }
  }

  /* ------------------------------------------------------------------------
     Signature Masthead Header & Navigation Renderer
     ------------------------------------------------------------------------ */
  function buildHeaderHtml() {
    const data = getData();
    const store = getStore();
    const page = getCurrentPageFile();
    const user = store.getCurrentUser();
    const cartCount = store.getCartTotalCount();
    const logoSrc = data.BUSINESS_RULES.ASSETS.LOGO_DARK_MARK;
    const whatsappUrl = 'https://wa.me/' + data.BUSINESS_RULES.WHATSAPP_NUMBER;

    const categoryDropdownItems = data.CATEGORIES.map(function (cat) {
      return (
        '<a class="dropdown-item sphotik-mega-item" href="catalog.html?category=' +
        encodeURIComponent(cat.slug) + '">' + escapeHtml(cat.name_bn) + '</a>'
      );
    }).join('');

    const isCatalogActive = page === 'catalog.html' || page === 'book.html';
    const isAuthActive = page === 'login.html' || page === 'signup.html' || page === 'profile.html';
    const authHref = user.logged_in ? 'profile.html' : 'login.html';
    const authLabel = user.logged_in ? 'আমার প্রোফাইল' : 'লগইন';
    const cartBadgeHtml =
      cartCount > 0
        ? '<span class="sphotik-cart-badge" data-cart-badge>' + store.toBnDigits(cartCount) + '</span>'
        : '<span class="sphotik-cart-badge d-none" data-cart-badge>0</span>';

    return (
      '<header class="sphotik-header">' +
        '<!-- Row 1: Signature Centered SPHOTIK Masthead -->' +
        '<div class="container sphotik-container sphotik-masthead">' +
          '<!-- Desktop Masthead (>= 992px): Search Left · Signature Centered SPHOTIK · Actions Right -->' +
          '<div class="row align-items-center d-none d-lg-flex">' +
            '<!-- Left: Search Bar with Search Button -->' +
            '<div class="col-lg-4">' +
              '<div class="sphotik-search-wrap sphotik-search-desktop" data-search-box="desktop">' +
                '<i class="bi bi-search sphotik-search-icon" aria-hidden="true"></i>' +
                '<input type="search" class="sphotik-search-input" placeholder="বই বা লেখক খুঁজুন..." aria-label="বই খুঁজুন" autocomplete="off" data-search-input>' +
                '<button type="button" class="sphotik-search-btn" data-search-submit>খুঁজুন</button>' +
                '<div class="sphotik-search-dropdown d-none" data-search-dropdown role="listbox" aria-label="অনুসন্ধানের ফলাফল"></div>' +
              '</div>' +
            '</div>' +

            '<!-- Center: Mandatory Hero SPHOTIK Masthead -->' +
            '<div class="col-lg-4 text-center">' +
              '<a href="index.html" class="sphotik-brand-link">' +
                '<span class="sphotik-brand-row">' +
                  '<img src="' + escapeHtml(logoSrc) + '" alt="SPHOTIK প্রতীক" class="sphotik-logo-mark">' +
                  '<span class="sphotik-wordmark">SPHOTIK</span>' +
                '</span>' +
                '<span class="sphotik-subtitle">সদস্যভিত্তিক লাইব্রেরি · বাংলাদেশ</span>' +
              '</a>' +
            '</div>' +

            '<!-- Right: Cart, Profile/Login & WhatsApp Pill (Strictly NO language toggle) -->' +
            '<div class="col-lg-4">' +
              '<div class="d-flex align-items-center justify-content-end gap-2">' +
                '<button type="button" class="btn btn-icon" data-bs-toggle="offcanvas" data-bs-target="#sphotikCartOffcanvas" aria-controls="sphotikCartOffcanvas" aria-label="কার্ট দেখুন" title="কার্ট">' +
                  '<i class="bi bi-bag" aria-hidden="true"></i>' +
                  cartBadgeHtml +
                '</button>' +
                '<a href="' + authHref + '" class="btn btn-icon" aria-label="' + authLabel + '" title="' + authLabel + '">' +
                  '<i class="bi ' + (user.logged_in ? 'bi-person-check' : 'bi-person') + '" aria-hidden="true"></i>' +
                '</a>' +
              '</div>' +
            '</div>' +
          '</div>' +

          '<!-- Mobile / Tablet Compact Masthead (< 992px) -->' +
          '<div class="d-flex d-lg-none align-items-center justify-content-between gap-2">' +
            '<button type="button" class="btn btn-icon" data-bs-toggle="offcanvas" data-bs-target="#sphotikMobileMenu" aria-controls="sphotikMobileMenu" aria-label="মেনু খুলুন">' +
              '<i class="bi bi-list fs-5" aria-hidden="true"></i>' +
            '</button>' +
            '<a href="index.html" class="sphotik-brand-link text-center">' +
              '<span class="sphotik-brand-row">' +
                '<img src="' + escapeHtml(logoSrc) + '" alt="SPHOTIK প্রতীক" class="sphotik-logo-mark">' +
                '<span class="sphotik-wordmark">SPHOTIK</span>' +
              '</span>' +
              '<span class="sphotik-subtitle">সদস্যভিত্তিক লাইব্রেরি · বাংলাদেশ</span>' +
            '</a>' +
            '<div class="d-flex align-items-center gap-1">' +
              '<button type="button" class="btn btn-icon" data-bs-toggle="offcanvas" data-bs-target="#sphotikCartOffcanvas" aria-controls="sphotikCartOffcanvas" aria-label="কার্ট দেখুন">' +
                '<i class="bi bi-bag" aria-hidden="true"></i>' +
                cartBadgeHtml +
              '</button>' +
            '</div>' +
          '</div>' +
        '</div>' +
      '</header>' +

      '<!-- Row 2: Sticky Desktop Navigation Bar (sticks slim on scroll with Search + Menu + Cart) -->' +
      '<nav class="sphotik-nav-bar d-none d-lg-block" id="sphotikDesktopStickyNav" aria-label="প্রধান নেভিগেশন">' +
        '<div class="container sphotik-container">' +
          '<div class="sphotik-desktop-nav-inner">' +
            '<div class="sphotik-desktop-sticky-only sphotik-sticky-search-col">' +
              '<div class="sphotik-search-wrap sphotik-search-compact" data-search-box="desktop-sticky">' +
                '<i class="bi bi-search sphotik-search-icon" aria-hidden="true"></i>' +
                '<input type="search" class="sphotik-search-input" placeholder="বই বা লেখক খুঁজুন..." aria-label="বই খুঁজুন" autocomplete="off" data-search-input>' +
                '<button type="button" class="sphotik-search-btn" data-search-submit>খুঁজুন</button>' +
                '<div class="sphotik-search-dropdown d-none" data-search-dropdown role="listbox" aria-label="অনুসন্ধানের ফলাফল"></div>' +
              '</div>' +
            '</div>' +
            '<ul class="nav justify-content-center align-items-center gap-1 flex-nowrap">' +
              '<li class="nav-item dropdown">' +
                '<a class="nav-link sphotik-nav-link dropdown-toggle ' + (isCatalogActive ? 'active' : '') + '" href="catalog.html" role="button" data-bs-toggle="dropdown" aria-expanded="false">লাইব্রেরি</a>' +
                '<div class="dropdown-menu sphotik-mega-menu">' +
                  '<div class="sphotik-mega-header">' +
                    '<span class="eyebrow-label mb-0">বিষয়সমূহ</span>' +
                    '<a class="small fw-semibold text-brand text-decoration-none" href="catalog.html">সব বই দেখুন <i class="bi bi-arrow-right-short" aria-hidden="true"></i></a>' +
                  '</div>' +
                  '<div class="sphotik-mega-grid">' + categoryDropdownItems + '</div>' +
                '</div>' +
              '</li>' +
              '<li class="nav-item"><a class="nav-link sphotik-nav-link ' + (page === 'membership.html' ? 'active' : '') + '" href="membership.html">সদস্য হোন</a></li>' +
              '<li class="nav-item"><a class="nav-link sphotik-nav-link ' + (page === 'donate.html' ? 'active' : '') + '" href="donate.html">বই ডোনেশন</a></li>' +
              '<li class="nav-item"><a class="nav-link sphotik-nav-link ' + (page === 'rules.html' ? 'active' : '') + '" href="rules.html">সদস্য হওয়ার নিয়মাবলি</a></li>' +
              '<li class="nav-item sphotik-desktop-unstuck-only"><a class="nav-link sphotik-nav-link ' + (isAuthActive ? 'active' : '') + '" href="' + authHref + '">' + authLabel + '</a></li>' +
            '</ul>' +
            '<div class="sphotik-desktop-sticky-only sphotik-sticky-cart-col gap-2">' +
              '<button type="button" class="btn btn-icon" data-bs-toggle="offcanvas" data-bs-target="#sphotikCartOffcanvas" aria-controls="sphotikCartOffcanvas" aria-label="কার্ট দেখুন" title="কার্ট">' +
                '<i class="bi bi-bag" aria-hidden="true"></i>' +
                cartBadgeHtml +
              '</button>' +
              '<a href="' + authHref + '" class="btn btn-icon" aria-label="' + authLabel + '" title="' + authLabel + '">' +
                '<i class="bi ' + (user.logged_in ? 'bi-person-check' : 'bi-person') + '" aria-hidden="true"></i>' +
              '</a>' +
            '</div>' +
          '</div>' +
        '</div>' +
      '</nav>' +

      '<!-- Sticky Mobile Search Bar (sticks on scroll with Hamburger + Search + Cart) -->' +
      '<div class="sphotik-mobile-search d-lg-none" id="sphotikMobileStickySearch">' +
        '<div class="container sphotik-container">' +
          '<div class="sphotik-mobile-sticky-row">' +
            '<button type="button" class="btn btn-icon sphotik-sticky-only-btn" data-bs-toggle="offcanvas" data-bs-target="#sphotikMobileMenu" aria-controls="sphotikMobileMenu" aria-label="মেনু খুলুন">' +
              '<i class="bi bi-list fs-5" aria-hidden="true"></i>' +
            '</button>' +
            '<div class="sphotik-search-wrap flex-grow-1 min-w-0" data-search-box="mobile">' +
              '<i class="bi bi-search sphotik-search-icon" aria-hidden="true"></i>' +
              '<input type="search" class="sphotik-search-input" placeholder="বই, লেখক বা প্রকাশনী খুঁজুন..." aria-label="বই খুঁজুন" autocomplete="off" data-search-input>' +
              '<button type="button" class="sphotik-search-btn" data-search-submit>খুঁজুন</button>' +
              '<div class="sphotik-search-dropdown d-none" data-search-dropdown role="listbox" aria-label="অনুসন্ধানের ফলাফল"></div>' +
            '</div>' +
            '<button type="button" class="btn btn-icon sphotik-sticky-only-btn" data-bs-toggle="offcanvas" data-bs-target="#sphotikCartOffcanvas" aria-controls="sphotikCartOffcanvas" aria-label="কার্ট দেখুন">' +
              '<i class="bi bi-bag" aria-hidden="true"></i>' +
              cartBadgeHtml +
            '</button>' +
          '</div>' +
        '</div>' +
      '</div>' +

      '<!-- Mobile Navigation Offcanvas -->' +
      '<div class="offcanvas offcanvas-start" tabindex="-1" id="sphotikMobileMenu" aria-labelledby="sphotikMobileMenuLabel">' +
        '<div class="offcanvas-header">' +
          '<a href="index.html" class="d-inline-flex align-items-center gap-2 text-decoration-none text-ink" id="sphotikMobileMenuLabel">' +
            '<img src="' + escapeHtml(logoSrc) + '" alt="SPHOTIK" class="sphotik-logo-mark" style="width: 28px; height: 28px;">' +
            '<span class="sphotik-wordmark fs-5 ps-0">SPHOTIK</span>' +
          '</a>' +
          '<button type="button" class="btn-close" data-bs-dismiss="offcanvas" aria-label="বন্ধ করুন"></button>' +
        '</div>' +
        '<div class="offcanvas-body d-flex flex-column">' +
          '<ul class="nav flex-column gap-1 mb-3">' +
            '<li class="nav-item"><a class="nav-link sphotik-nav-link ' + (page === 'index.html' ? 'active' : '') + '" href="index.html">হোম</a></li>' +
            '<li class="nav-item"><a class="nav-link sphotik-nav-link ' + (isCatalogActive ? 'active' : '') + '" href="catalog.html">সব বই দেখুন</a></li>' +
            '<li class="nav-item"><a class="nav-link sphotik-nav-link ' + (page === 'membership.html' ? 'active' : '') + '" href="membership.html">সদস্য হোন</a></li>' +
            '<li class="nav-item"><a class="nav-link sphotik-nav-link ' + (page === 'donate.html' ? 'active' : '') + '" href="donate.html">বই ডোনেশন</a></li>' +
            '<li class="nav-item"><a class="nav-link sphotik-nav-link ' + (page === 'rules.html' ? 'active' : '') + '" href="rules.html">সদস্য হওয়ার নিয়মাবলি</a></li>' +
            '<li class="nav-item"><a class="nav-link sphotik-nav-link ' + (isAuthActive ? 'active' : '') + '" href="' + authHref + '">' + authLabel + '</a></li>' +
          '</ul>' +
          '<hr class="editorial-rule my-2">' +
          '<div class="eyebrow-label mt-2 mb-2 px-2">বিষয়সমূহ</div>' +
          '<div class="sphotik-mobile-cat-cloud d-flex flex-wrap gap-1 px-2 mb-4">' +
            data.CATEGORIES.map(function (cat) {
              return (
                '<a href="catalog.html?category=' + encodeURIComponent(cat.slug) +
                '" class="sphotik-badge badge-neutral text-decoration-none">' +
                escapeHtml(cat.name_bn) + '</a>'
              );
            }).join('') +
          '</div>' +
          '<div class="mt-auto pt-3 border-top">' +
            '<a href="' + whatsappUrl + '" target="_blank" rel="noopener noreferrer" class="btn btn-whatsapp w-100">' +
              '<i class="bi bi-whatsapp" aria-hidden="true"></i>' +
              '<span>WhatsApp করুন</span>' +
            '</a>' +
          '</div>' +
        '</div>' +
      '</div>'
    );
  }

  /* ------------------------------------------------------------------------
     Cart Offcanvas Mount (Step 8 cart.js hydrates #cartOffcanvasBody / Footer)
     ------------------------------------------------------------------------ */
  function ensureCartOffcanvas() {
    if (document.getElementById('sphotikCartOffcanvas')) return;
    const wrapper = document.createElement('div');
    wrapper.innerHTML =
      '<div class="offcanvas offcanvas-end" tabindex="-1" id="sphotikCartOffcanvas" aria-labelledby="sphotikCartOffcanvasLabel">' +
        '<div class="offcanvas-header">' +
          '<div>' +
            '<h2 class="offcanvas-title h5 mb-0" id="sphotikCartOffcanvasLabel">আপনার বইয়ের ব্যাগ</h2>' +
            '<div class="small text-muted-ink">ধারের বই ও নতুন কপি একসাথে</div>' +
          '</div>' +
          '<button type="button" class="btn-close" data-bs-dismiss="offcanvas" aria-label="বন্ধ করুন"></button>' +
        '</div>' +
        '<div class="offcanvas-body" id="cartOffcanvasBody"></div>' +
        '<div class="border-top p-3 bg-paper" id="cartOffcanvasFooter"></div>' +
      '</div>';
    document.body.appendChild(wrapper.firstElementChild);
  }

  function renderDefaultCartFallback() {
    // If Step 8 cart.js has registered a custom renderer, delegate to it
    if (global.SphotikCart && typeof global.SphotikCart.render === 'function') {
      global.SphotikCart.render();
      return;
    }

    const body = document.getElementById('cartOffcanvasBody');
    const footer = document.getElementById('cartOffcanvasFooter');
    if (!body || !footer) return;

    const store = getStore();
    const borrowBooks = store.getBorrowCartBooks();
    const buyItems = store.getBuyCartItems();

    if (borrowBooks.length === 0 && buyItems.length === 0) {
      body.innerHTML =
        '<div class="text-center py-5 px-3">' +
          '<i class="bi bi-bag text-muted-ink fs-2 d-block mb-2" aria-hidden="true"></i>' +
          '<p class="mb-1 fw-medium">আপনার ব্যাগে এখনো কোনো বই নেই</p>' +
          '<p class="small text-muted-ink mb-3">লাইব্রেরি থেকে পছন্দের বই ধারের তালিকায় যোগ করুন।</p>' +
          '<a href="catalog.html" class="btn btn-sphotik-outline btn-sm">লাইব্রেরি ঘুরে দেখুন</a>' +
        '</div>';
      footer.innerHTML =
        '<a href="catalog.html" class="btn btn-sphotik w-100">বই বাছাই করুন</a>';
      return;
    }

    const listHtml = borrowBooks.map(function (b) {
      return (
        '<div class="d-flex justify-content-between align-items-center py-2 border-bottom">' +
          '<div>' +
            '<div class="small fw-semibold">' + escapeHtml(b.title_bn) + '</div>' +
            '<div class="small text-muted-ink">' + escapeHtml(b.author_bn) + ' · ' + store.formatBDT(b.mrp) + '</div>' +
          '</div>' +
          '<span class="sphotik-badge badge-sage">ধার</span>' +
        '</div>'
      );
    }).join('') +
    buyItems.map(function (item) {
      return (
        '<div class="d-flex justify-content-between align-items-center py-2 border-bottom">' +
          '<div>' +
            '<div class="small fw-semibold">' + escapeHtml(item.book.title_bn) + '</div>' +
            '<div class="small text-muted-ink">নতুন কপি × ' + store.toBnDigits(item.qty) + ' · ' + store.formatBDT(item.subtotal) + '</div>' +
          '</div>' +
          '<span class="sphotik-badge badge-neutral">ক্রয়</span>' +
        '</div>'
      );
    }).join('');

    body.innerHTML = listHtml;
    footer.innerHTML =
      '<a href="checkout.html" class="btn btn-sphotik w-100">চেকআউটে যান</a>';
  }

  /* ------------------------------------------------------------------------
     Minimal 3-Column Editorial Footer + Discreet Preview Mode Bar
     ------------------------------------------------------------------------ */
  function buildFooterHtml() {
    const data = getData();
    const store = getStore();
    const persona = store.getState().currentPersona;
    const lockupSrc = data.BUSINESS_RULES.ASSETS.LOGO_DARK_LOCKUP;
    const whatsappUrl = 'https://wa.me/' + data.BUSINESS_RULES.WHATSAPP_NUMBER;

    return (
      '<footer class="sphotik-footer">' +
        '<div class="container sphotik-container py-5">' +
          '<div class="row g-4">' +
            '<!-- Column 1: About Sphotik -->' +
            '<div class="col-md-5">' +
              '<a href="index.html" class="d-inline-block mb-3">' +
                '<img src="' + escapeHtml(lockupSrc) + '" alt="SPHOTIK" class="sphotik-lockup-img">' +
              '</a>' +
              '<p class="small text-muted-ink mb-2" style="max-width: 340px;">' +
                'সদস্যভিত্তিক বাংলা পাঠাগার। পুরোনো বই প্রদান অথবা লাইব্রেরি উন্নয়ন তহবিলে অবদান রেখে 3 বছরের জন্য সদস্য হোন—30 দিনের জন্য পছন্দের বই ধার নিন।' +
              '</p>' +
              '<div class="small text-muted-ink">সদস্যভিত্তিক লাইব্রেরি · বাংলাদেশ</div>' +
            '</div>' +

            '<!-- Column 2: Quick Links -->' +
            '<div class="col-6 col-md-3">' +
              '<h3 class="h6 mb-3">দ্রুত লিংক</h3>' +
              '<ul class="list-unstyled mb-0">' +
                '<li><a href="catalog.html" class="sphotik-footer-link">লাইব্রেরি</a></li>' +
                '<li><a href="membership.html" class="sphotik-footer-link">সদস্য হোন</a></li>' +
                '<li><a href="donate.html" class="sphotik-footer-link">বই ডোনেশন</a></li>' +
                '<li><a href="rules.html" class="sphotik-footer-link">নিয়মাবলি</a></li>' +
                '<li><a href="request.html" class="sphotik-footer-link">বইয়ের অনুরোধ</a></li>' +
              '</ul>' +
            '</div>' +

            '<!-- Column 3: Contact Info -->' +
            '<div class="col-6 col-md-4">' +
              '<h3 class="h6 mb-3">যোগাযোগ</h3>' +
              '<ul class="list-unstyled small text-muted-ink mb-0 d-flex flex-column gap-2">' +
                '<li>' +
                  '<i class="bi bi-envelope me-2 text-brand" aria-hidden="true"></i>' +
                  '<a href="mailto:' + escapeHtml(data.BUSINESS_RULES.CONTACT_EMAIL) + '" class="text-muted-ink">' +
                    escapeHtml(data.BUSINESS_RULES.CONTACT_EMAIL) +
                  '</a>' +
                '</li>' +
                '<li>' +
                  '<i class="bi bi-whatsapp me-2 text-brand" aria-hidden="true"></i>' +
                  '<a href="' + whatsappUrl + '" target="_blank" rel="noopener noreferrer" class="text-muted-ink">হোয়াটসঅ্যাপে বার্তা পাঠান</a>' +
                '</li>' +
                '<li>' +
                  '<i class="bi bi-geo-alt me-2 text-brand" aria-hidden="true"></i>' +
                  '<span>ঢাকা, বাংলাদেশ</span>' +
                '</li>' +
              '</ul>' +
            '</div>' +
          '</div>' +
        '</div>' +

        '<!-- Discreet Bottom Bar + Role Preview Switcher -->' +
        '<div class="sphotik-preview-bar py-3">' +
          '<div class="container sphotik-container d-flex flex-column flex-md-row align-items-center justify-content-between gap-2">' +
            '<div class="small text-muted-ink">© 2026 SPHOTIK · সর্বস্বত্ব সংরক্ষিত</div>' +
            '<div class="d-flex align-items-center flex-wrap justify-content-center gap-2">' +
              '<span class="small text-muted-ink">প্রিভিউ মোড:</span>' +
              '<button type="button" class="sphotik-preview-btn ' + (persona === 'guest' ? 'is-active' : '') + '" data-persona-switch="guest">অতিথি</button>' +
              '<button type="button" class="sphotik-preview-btn ' + (persona === 'pending' ? 'is-active' : '') + '" data-persona-switch="pending">অপেক্ষমাণ সদস্য</button>' +
              '<button type="button" class="sphotik-preview-btn ' + (persona === 'active' ? 'is-active' : '') + '" data-persona-switch="active">সক্রিয় সদস্য</button>' +
            '</div>' +
          '</div>' +
        '</div>' +
      '</footer>'
    );
  }

  /* ------------------------------------------------------------------------
     Live Bangla + Banglish + English Search Dropdown Controller
     ------------------------------------------------------------------------ */
  function renderSearchDropdown(dropdownEl, query) {
    const store = getStore();
    const trimmed = String(query || '').trim();
    if (!trimmed) {
      dropdownEl.innerHTML = '';
      dropdownEl.classList.add('d-none');
      return;
    }

    const matches = store.searchBooks(trimmed, { limit: 6 });

    if (matches.length === 0) {
      dropdownEl.innerHTML =
        '<div class="p-3 text-center small text-muted-ink">' +
          '<div class="mb-2">“' + escapeHtml(trimmed) + '” নামে কোনো বই পাওয়া যায়নি।</div>' +
          '<a href="request.html?title=' + encodeURIComponent(trimmed) + '" class="text-brand fw-medium">' +
            'নতুন বইয়ের অনুরোধ করুন <i class="bi bi-arrow-right-short" aria-hidden="true"></i>' +
          '</a>' +
        '</div>';
      dropdownEl.classList.remove('d-none');
      return;
    }

    const rowsHtml = matches.map(function (book) {
      const avail = book.available_copies > 0;
      return (
        '<a href="book.html?id=' + encodeURIComponent(book.id) + '" class="sphotik-search-item" role="option">' +
          '<div class="sphotik-search-thumb">' + renderBookCover(book, { size: 'xs' }) + '</div>' +
          '<div class="flex-grow-1 min-w-0">' +
            '<div class="small fw-semibold text-truncate">' + escapeHtml(book.title_bn) + '</div>' +
            '<div class="small text-muted-ink text-truncate">' + escapeHtml(book.author_bn) + '</div>' +
            '<div class="d-flex align-items-center gap-2 mt-1" style="font-size: 0.76rem;">' +
              '<span class="fw-semibold text-ink">' + store.formatBDT(book.mrp) + '</span>' +
              '<span class="text-muted-ink">·</span>' +
              '<span class="' + (avail ? 'text-brand' : '') + '" style="' + (avail ? '' : 'color: var(--amber-text);') + '">' +
                '<span class="status-dot ' + (avail ? 'status-dot-available' : 'status-dot-loaned') + ' me-1"></span>' +
                (avail ? 'পাওয়া যাবে' : 'ধারে আছে') +
              '</span>' +
            '</div>' +
          '</div>' +
        '</a>'
      );
    }).join('');

    const footerHtml =
      '<a href="catalog.html?q=' + encodeURIComponent(trimmed) + '" class="sphotik-search-footer">' +
        '<span>সব ফলাফল দেখুন</span>' +
        '<i class="bi bi-arrow-right" aria-hidden="true"></i>' +
      '</a>';

    dropdownEl.innerHTML = rowsHtml + footerHtml;
    dropdownEl.classList.remove('d-none');
  }

  function bindSearchBoxes(rootEl) {
    const boxes = rootEl.querySelectorAll('[data-search-box]');
    boxes.forEach(function (box) {
      const input = box.querySelector('[data-search-input]');
      const dropdown = box.querySelector('[data-search-dropdown]');
      if (!input || !dropdown) return;

      input.addEventListener('input', function () {
        renderSearchDropdown(dropdown, input.value);
      });

      input.addEventListener('focus', function () {
        if (input.value.trim()) {
          renderSearchDropdown(dropdown, input.value);
        }
      });

      const submitBtn = box.querySelector('[data-search-submit]');
      if (submitBtn) {
        submitBtn.addEventListener('click', function () {
          const val = input.value.trim();
          if (val) {
            window.location.href = 'catalog.html?q=' + encodeURIComponent(val);
          } else {
            input.focus();
          }
        });
      }

      input.addEventListener('keydown', function (e) {
        if (e.key === 'Escape') {
          dropdown.classList.add('d-none');
          input.blur();
        } else if (e.key === 'Enter') {
          const val = input.value.trim();
          if (val) {
            e.preventDefault();
            window.location.href = 'catalog.html?q=' + encodeURIComponent(val);
          }
        }
      });
    });

    if (!global.__sphotikSearchOutsideBound) {
      global.__sphotikSearchOutsideBound = true;
      document.addEventListener('click', function (e) {
        const allBoxes = document.querySelectorAll('[data-search-box]');
        allBoxes.forEach(function (box) {
          if (!box.contains(e.target)) {
            const dd = box.querySelector('[data-search-dropdown]');
            if (dd) dd.classList.add('d-none');
          }
        });
      });
    }

    if (!global.__sphotikPlaceholderAnimStarted) {
      global.__sphotikPlaceholderAnimStarted = true;
      startSearchPlaceholderTypewriter();
    }
  }

  function startSearchPlaceholderTypewriter() {
    if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;

    function splitGraphemes(text) {
      if (typeof Intl !== 'undefined' && Intl.Segmenter) {
        const seg = new Intl.Segmenter('bn', { granularity: 'grapheme' });
        const out = [];
        for (const item of seg.segment(text)) out.push(item.segment);
        return out;
      }
      return Array.from(text);
    }

    const phrases = [
      'বই খুঁজুন (যেমন: যদ্যপি আমার গুরু)...',
      'লেখক খুঁজুন (যেমন: হুমায়ূন আহমেদ)...',
      'প্রকাশনী খুঁজুন (যেমন: প্রথমা, ঐতিহ্য)...',
      'বাংলিশে খুঁজুন (যেমন: jodyopi, 1984)...',
      'বই খুঁজুন (যেমন: পদ্মানদীর মাঝি)...'
    ].map(splitGraphemes);

    let phraseIdx = 0;
    let charIdx = 0;
    let deleting = false;

    function tick() {
      const inputs = Array.from(document.querySelectorAll('[data-search-box] [data-search-input]'));
      if (!inputs.length) {
        setTimeout(tick, 600);
        return;
      }
      const anyFocused = inputs.some(function (inp) {
        return document.activeElement === inp || (inp.value && inp.value.length > 0);
      });
      if (anyFocused) {
        setTimeout(tick, 500);
        return;
      }

      const current = phrases[phraseIdx];
      if (!deleting) {
        charIdx += 1;
        const txt = current.slice(0, charIdx).join('');
        inputs.forEach(function (inp) { inp.setAttribute('placeholder', txt); });
        if (charIdx >= current.length) {
          deleting = true;
          setTimeout(tick, 1800);
          return;
        }
        setTimeout(tick, 68);
      } else {
        charIdx -= 1;
        const txt = current.slice(0, charIdx).join('');
        inputs.forEach(function (inp) { inp.setAttribute('placeholder', txt); });
        if (charIdx <= 0) {
          deleting = false;
          phraseIdx = (phraseIdx + 1) % phrases.length;
          setTimeout(tick, 320);
          return;
        }
        setTimeout(tick, 34);
      }
    }

    setTimeout(tick, 700);
  }

  /* ------------------------------------------------------------------------
     Footer Preview Switcher Binding
     ------------------------------------------------------------------------ */
  function bindPreviewSwitcher(footerMount) {
    const labels = {
      guest: 'অতিথি',
      pending: 'অপেক্ষমাণ সদস্য',
      active: 'সক্রিয় সদস্য'
    };
    const buttons = footerMount.querySelectorAll('[data-persona-switch]');
    buttons.forEach(function (btn) {
      btn.addEventListener('click', function () {
        const targetPersona = btn.getAttribute('data-persona-switch');
        getStore().setPersona(targetPersona);
        showToast('প্রিভিউ মোড পরিবর্তন হয়েছে: ' + (labels[targetPersona] || targetPersona), 'success');
        document.dispatchEvent(new CustomEvent('sphotik:persona-change', {
          detail: { persona: targetPersona }
        }));
      });
    });
  }

  /* ------------------------------------------------------------------------
     Mobile Fixed Bottom Navigation Bar (< 992px)
     ------------------------------------------------------------------------ */
  function ensureMobileBottomNav() {
    const data = getData();
    const store = getStore();
    const user = store.getCurrentUser();
    const page = getCurrentPageFile();
    const cartCount = store.getCartTotalCount();
    const isHome = page === 'index.html';
    const isAccount = page === 'profile.html' || page === 'login.html' || page === 'signup.html';
    const authHref = user.logged_in ? 'profile.html' : 'login.html';
    const whatsappUrl = 'https://wa.me/' + data.BUSINESS_RULES.WHATSAPP_NUMBER;

    let wrap = document.getElementById('sphotikMobileBottomWrap');
    if (!wrap) {
      wrap = document.createElement('div');
      wrap.id = 'sphotikMobileBottomWrap';
      document.body.appendChild(wrap);
    }

    wrap.innerHTML =
      '<a href="' + whatsappUrl + '" target="_blank" rel="noopener noreferrer" class="sphotik-mobile-wa-fab" aria-label="WhatsApp-এ যোগাযোগ করুন" title="WhatsApp করুন">' +
        '<i class="bi bi-whatsapp" aria-hidden="true"></i>' +
      '</a>' +
      '<nav class="sphotik-bottom-nav d-lg-none" aria-label="মোবাইল নেভিগেশন">' +
        '<a href="index.html" class="sphotik-bottom-nav-item ' + (isHome ? 'is-active' : '') + '">' +
          '<span class="sphotik-bottom-nav-icon"><i class="bi ' + (isHome ? 'bi-house-fill' : 'bi-house') + '" aria-hidden="true"></i></span>' +
          '<span class="sphotik-bottom-nav-label">হোম</span>' +
        '</a>' +
        '<button type="button" class="sphotik-bottom-nav-item" data-bs-toggle="offcanvas" data-bs-target="#sphotikMobileMenu" aria-controls="sphotikMobileMenu">' +
          '<span class="sphotik-bottom-nav-icon"><i class="bi bi-grid" aria-hidden="true"></i></span>' +
          '<span class="sphotik-bottom-nav-label">মেনু</span>' +
        '</button>' +
        '<button type="button" class="sphotik-bottom-nav-item" data-bs-toggle="offcanvas" data-bs-target="#sphotikCartOffcanvas" aria-controls="sphotikCartOffcanvas">' +
          '<span class="sphotik-bottom-nav-icon">' +
            '<i class="bi bi-bag" aria-hidden="true"></i>' +
            '<span class="sphotik-bottom-nav-badge ' + (cartCount > 0 ? '' : 'd-none') + '" data-cart-badge>' + store.toBnDigits(cartCount) + '</span>' +
          '</span>' +
          '<span class="sphotik-bottom-nav-label">কার্ট</span>' +
        '</button>' +
        '<button type="button" class="sphotik-bottom-nav-item" id="mobileBottomSearchBtn">' +
          '<span class="sphotik-bottom-nav-icon"><i class="bi bi-search" aria-hidden="true"></i></span>' +
          '<span class="sphotik-bottom-nav-label">খুঁজুন</span>' +
        '</button>' +
        '<a href="' + authHref + '" class="sphotik-bottom-nav-item ' + (isAccount ? 'is-active' : '') + '">' +
          '<span class="sphotik-bottom-nav-icon"><i class="bi ' + (isAccount ? 'bi-person-fill' : 'bi-person') + '" aria-hidden="true"></i></span>' +
          '<span class="sphotik-bottom-nav-label">' + (user.logged_in ? 'প্রোফাইল' : 'অ্যাকাউন্ট') + '</span>' +
        '</a>' +
      '</nav>';

    const searchBtn = document.getElementById('mobileBottomSearchBtn');
    if (searchBtn) {
      searchBtn.addEventListener('click', function () {
        const input = document.querySelector('[data-search-box="mobile"] [data-search-input]');
        if (input) {
          window.scrollTo({ top: 0, behavior: 'smooth' });
          setTimeout(function () { input.focus(); }, 220);
        } else {
          window.location.href = 'catalog.html';
        }
      });
    }
  }

  /* ------------------------------------------------------------------------
     Mount & Sync Layout
     ------------------------------------------------------------------------ */
  function renderLayout() {
    const headerMount = document.getElementById('app-header');
    const footerMount = document.getElementById('app-footer');

    if (headerMount) {
      headerMount.innerHTML = buildHeaderHtml();
      bindSearchBoxes(headerMount);
      var stickyBar = document.getElementById('sphotikMobileStickySearch');
      var desktopNav = document.getElementById('sphotikDesktopStickyNav');
      if (!global.__sphotikStickyScrollBound) {
        global.__sphotikStickyScrollBound = true;
        window.addEventListener('scroll', function () {
          var y = window.scrollY;
          var el = document.getElementById('sphotikMobileStickySearch');
          var dnav = document.getElementById('sphotikDesktopStickyNav');
          if (el) el.classList.toggle('is-stuck', y > 64);
          if (dnav) dnav.classList.toggle('is-stuck', y > 92);
        }, { passive: true });
      }
      if (stickyBar) stickyBar.classList.toggle('is-stuck', window.scrollY > 64);
      if (desktopNav) desktopNav.classList.toggle('is-stuck', window.scrollY > 92);
    }

    ensureCartOffcanvas();
    renderDefaultCartFallback();
    ensureMobileBottomNav();

    if (footerMount) {
      footerMount.innerHTML = buildFooterHtml();
      bindPreviewSwitcher(footerMount);
    }
  }

  function updateCartBadges() {
    const store = getStore();
    const count = store.getCartTotalCount();
    const badges = document.querySelectorAll('[data-cart-badge]');
    badges.forEach(function (badge) {
      if (count > 0) {
        badge.textContent = store.toBnDigits(count);
        badge.classList.remove('d-none');
      } else {
        badge.textContent = '0';
        badge.classList.add('d-none');
      }
    });
    renderDefaultCartFallback();
  }

  function init() {
    if (!getData() || !getStore()) return;
    renderLayout();

    if (!global.__sphotikLayoutSubscribed) {
      global.__sphotikLayoutSubscribed = true;
      let lastPersona = getStore().getState().currentPersona;
      getStore().subscribe(function (nextState) {
        if (nextState.currentPersona !== lastPersona) {
          lastPersona = nextState.currentPersona;
          renderLayout();
        } else {
          updateCartBadges();
        }
      });
    }
  }

  if (typeof document !== 'undefined') {
    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', init);
    } else {
      init();
    }
  }

  const SphotikLayout = {
    init: init,
    renderLayout: renderLayout,
    renderBookCover: renderBookCover,
    showToast: showToast,
    escapeHtml: escapeHtml
  };

  global.SphotikLayout = SphotikLayout;
  global.showToast = showToast;
})(typeof window !== 'undefined' ? window : globalThis);
