/* ==========================================================================
   SPHOTIK (স্ফটিক) — Library Catalog Controller (catalog.html)
   Live Bangla + Banglish + English search, category/availability/buyable
   filters, sorting, URL param sync, and responsive desktop/mobile filters.
   ========================================================================== */

(function () {
  'use strict';

  const PER_PAGE = 16;

  const filterState = {
    query: '',
    categories: [], // selected category slugs
    author: '',
    publisher: '',
    availableOnly: false,
    buyableOnly: false,
    sort: 'newest', // 'newest' | 'price_asc' | 'price_desc'
    bookPurchaseEnabled: true,
    page: 1
  };

  function fetchCatalogFeatureFlags(data, store, layout) {
    const apiUrl = (window.SPHOTIK_API_BASE
      ? window.SPHOTIK_API_BASE.replace(/\/$/, '') + '/api/courier-fees/'
      : (window.location.port === '8000' ? '/api/courier-fees/' : 'http://127.0.0.1:8000/api/courier-fees/'));
    fetch(apiUrl)
      .then(function (r) { return r.json(); })
      .then(function (payload) {
        if (payload && payload.courier_fees && typeof payload.courier_fees.book_purchase_enabled === 'boolean') {
          filterState.bookPurchaseEnabled = payload.courier_fees.book_purchase_enabled;
          if (!filterState.bookPurchaseEnabled) {
            filterState.buyableOnly = false;
          }
          renderFilterPanels(data, layout);
          applyAndRender(data, store, layout);
        }
      })
      .catch(function () {});
  }

  function initCatalogPage() {
    const data = window.SphotikData;
    const store = window.SphotikStore;
    const layout = window.SphotikLayout;
    if (!data || !store || !layout) return;

    readInitialUrlParams(data);
    renderFilterPanels(data, layout);
    bindTopControls();
    applyAndRender(data, store, layout);
    fetchCatalogFeatureFlags(data, store, layout);
  }

  function readInitialUrlParams(data) {
    const params = new URLSearchParams(window.location.search);
    const q = params.get('q');
    const cat = params.get('category');
    const author = params.get('author');
    const publisher = params.get('publisher');

    if (q) {
      filterState.query = q.trim();
      const input = document.getElementById('catalogSearchInput');
      if (input) input.value = filterState.query;
    }

    if (cat && cat !== 'all') {
      const valid = data.CATEGORIES.some(function (c) { return c.slug === cat; });
      if (valid) {
        filterState.categories = [cat];
      }
    }

    if (author) filterState.author = author.trim();
    if (publisher) filterState.publisher = publisher.trim();
  }

  function buildFilterMarkup(data, layout, prefix) {
    const catChecks = data.CATEGORIES.map(function (cat) {
      const id = prefix + '-cat-' + cat.slug;
      const checked = filterState.categories.indexOf(cat.slug) !== -1 ? 'checked' : '';
      return (
        '<div class="form-check mb-2">' +
          '<input class="form-check-input" type="checkbox" value="' + layout.escapeHtml(cat.slug) + '" id="' + id + '" data-filter-category ' + checked + '>' +
          '<label class="form-check-label small" for="' + id + '">' + layout.escapeHtml(cat.name_bn) + '</label>' +
        '</div>'
      );
    }).join('');

    return (
      '<div class="sphotik-filter-group">' +
        '<div class="d-flex justify-content-between align-items-center mb-2">' +
          '<h2 class="h6 mb-0">বিষয়</h2>' +
          '<button type="button" class="btn btn-link btn-sm p-0 text-muted-ink text-decoration-none small" data-filter-reset>রিসেট</button>' +
        '</div>' +
        catChecks +
      '</div>' +

      '<div class="sphotik-filter-group">' +
        '<h2 class="h6 mb-2">প্রাপ্যতা</h2>' +
        '<div class="form-check">' +
          '<input class="form-check-input" type="checkbox" id="' + prefix + '-avail" data-filter-available ' + (filterState.availableOnly ? 'checked' : '') + '>' +
          '<label class="form-check-label small" for="' + prefix + '-avail">এখনই ধার নেওয়া যাবে</label>' +
        '</div>' +
      '</div>' +

      (filterState.bookPurchaseEnabled
        ? '<div class="sphotik-filter-group">' +
            '<h2 class="h6 mb-2">ক্রয় সুবিধা</h2>' +
            '<div class="form-check">' +
              '<input class="form-check-input" type="checkbox" id="' + prefix + '-buyable" data-filter-buyable ' + (filterState.buyableOnly ? 'checked' : '') + '>' +
              '<label class="form-check-label small" for="' + prefix + '-buyable">নতুন কপি কেনা যাবে</label>' +
            '</div>' +
          '</div>'
        : '')
    );
  }

  function renderFilterPanels(data, layout) {
    const desktopEl = document.getElementById('desktopFilterContainer');
    const mobileEl = document.getElementById('mobileFilterContainer');

    if (desktopEl) {
      desktopEl.innerHTML = buildFilterMarkup(data, layout, 'desk');
      bindFilterPanelEvents(desktopEl, data, layout);
    }
    if (mobileEl) {
      mobileEl.innerHTML = buildFilterMarkup(data, layout, 'mob');
      bindFilterPanelEvents(mobileEl, data, layout);
    }
  }

  function syncAllFilterInputs() {
    document.querySelectorAll('[data-filter-category]').forEach(function (el) {
      el.checked = filterState.categories.indexOf(el.value) !== -1;
    });
    document.querySelectorAll('[data-filter-available]').forEach(function (el) {
      el.checked = filterState.availableOnly;
    });
    document.querySelectorAll('[data-filter-buyable]').forEach(function (el) {
      el.checked = filterState.buyableOnly;
    });
  }

  function bindFilterPanelEvents(container, data, layout) {
    const store = window.SphotikStore;

    container.querySelectorAll('[data-filter-category]').forEach(function (cb) {
      cb.addEventListener('change', function () {
        const slug = cb.value;
        const idx = filterState.categories.indexOf(slug);
        if (cb.checked && idx === -1) {
          filterState.categories.push(slug);
        } else if (!cb.checked && idx !== -1) {
          filterState.categories.splice(idx, 1);
        }
        syncAllFilterInputs();
        applyAndRender(data, store, layout);
      });
    });

    const availCb = container.querySelector('[data-filter-available]');
    if (availCb) {
      availCb.addEventListener('change', function () {
        filterState.availableOnly = availCb.checked;
        syncAllFilterInputs();
        applyAndRender(data, store, layout);
      });
    }

    const buyCb = container.querySelector('[data-filter-buyable]');
    if (buyCb) {
      buyCb.addEventListener('change', function () {
        filterState.buyableOnly = buyCb.checked;
        syncAllFilterInputs();
        applyAndRender(data, store, layout);
      });
    }

    const resetBtn = container.querySelector('[data-filter-reset]');
    if (resetBtn) {
      resetBtn.addEventListener('click', function () {
        resetAllFilters(data, store, layout);
      });
    }
  }

  function bindTopControls() {
    const data = window.SphotikData;
    const store = window.SphotikStore;
    const layout = window.SphotikLayout;

    const searchInput = document.getElementById('catalogSearchInput');
    const clearBtn = document.getElementById('catalogSearchClear');
    const sortSelect = document.getElementById('catalogSortSelect');
    const emptyResetBtn = document.getElementById('emptyResetFiltersBtn');

    if (searchInput) {
      searchInput.addEventListener('input', function () {
        filterState.query = searchInput.value.trim();
        applyAndRender(data, store, layout);
      });
    }

    if (clearBtn) {
      clearBtn.addEventListener('click', function () {
        filterState.query = '';
        if (searchInput) {
          searchInput.value = '';
          searchInput.focus();
        }
        applyAndRender(data, store, layout);
      });
    }

    if (sortSelect) {
      sortSelect.addEventListener('change', function () {
        filterState.sort = sortSelect.value;
        applyAndRender(data, store, layout);
      });
    }

    if (emptyResetBtn) {
      emptyResetBtn.addEventListener('click', function () {
        resetAllFilters(data, store, layout);
      });
    }
  }

  function resetAllFilters(data, store, layout) {
    filterState.query = '';
    filterState.categories = [];
    filterState.author = '';
    filterState.publisher = '';
    filterState.availableOnly = false;
    filterState.buyableOnly = false;
    filterState.sort = 'newest';
    filterState.page = 1;

    const searchInput = document.getElementById('catalogSearchInput');
    const sortSelect = document.getElementById('catalogSortSelect');
    if (searchInput) searchInput.value = '';
    if (sortSelect) sortSelect.value = 'newest';

    syncAllFilterInputs();
    applyAndRender(data, store, layout);
  }

  function applyAndRender(data, store, layout) {
    filterState.page = 1;
    const clearBtn = document.getElementById('catalogSearchClear');
    if (clearBtn) {
      clearBtn.classList.toggle('d-none', !filterState.query);
    }

    // 1. Search (Bangla + Banglish + English)
    let books = store.searchBooks(filterState.query, {
      availableOnly: filterState.availableOnly,
      buyableOnly: filterState.buyableOnly
    });

    // 2. Category, Author & Publisher filters
    if (filterState.categories.length > 0) {
      books = books.filter(function (b) {
        return filterState.categories.indexOf(b.category_slug) !== -1;
      });
    }
    if (filterState.author) {
      books = books.filter(function (b) {
        return b.author_bn === filterState.author;
      });
    }
    if (filterState.publisher) {
      books = books.filter(function (b) {
        return b.publisher_bn === filterState.publisher;
      });
    }

    // 3. Sort (if no query or explicit price sort)
    if (filterState.sort === 'price_asc') {
      books = books.slice().sort(function (a, b) { return a.mrp - b.mrp; });
    } else if (filterState.sort === 'price_desc') {
      books = books.slice().sort(function (a, b) { return b.mrp - a.mrp; });
    } else if (!filterState.query) {
      books = books.slice().sort(function (a, b) { return b.id - a.id; });
    }

    renderActiveChips(data, store, layout);
    renderBooksGrid(books, store, layout);
  }

  function renderActiveChips(data, store, layout) {
    const chipsEl = document.getElementById('activeFilterChips');
    if (!chipsEl) return;

    const chips = [];

    if (filterState.query) {
      chips.push(
        '<span class="sphotik-badge badge-sage">' +
          'অনুসন্ধান: “' + layout.escapeHtml(filterState.query) + '”' +
        '</span>'
      );
    }

    filterState.categories.forEach(function (slug) {
      const cat = data.CATEGORIES.find(function (c) { return c.slug === slug; });
      if (cat) {
        chips.push(
          '<button type="button" class="sphotik-badge badge-neutral" data-remove-cat="' + layout.escapeHtml(slug) + '" style="cursor: pointer;">' +
            layout.escapeHtml(cat.name_bn) + ' <i class="bi bi-x" aria-hidden="true"></i>' +
          '</button>'
        );
      }
    });

    if (filterState.author) {
      chips.push('<span class="sphotik-badge badge-sage">লেখক: ' + layout.escapeHtml(filterState.author) + '</span>');
    }
    if (filterState.publisher) {
      chips.push('<span class="sphotik-badge badge-neutral">প্রকাশনী: ' + layout.escapeHtml(filterState.publisher) + '</span>');
    }
    if (filterState.availableOnly) {
      chips.push('<span class="sphotik-badge badge-sage">এখনই ধার নেওয়া যাবে</span>');
    }
    if (filterState.buyableOnly) {
      chips.push('<span class="sphotik-badge badge-neutral">নতুন কপি কেনা যাবে</span>');
    }

    if (chips.length === 0) {
      chipsEl.innerHTML = '';
      chipsEl.classList.add('d-none');
      return;
    }

    chipsEl.innerHTML =
      chips.join('') +
      '<button type="button" class="btn btn-link btn-sm p-0 ms-1 text-brand small" id="chipsClearAllBtn">সব মুছুন</button>';
    chipsEl.classList.remove('d-none');

    chipsEl.querySelectorAll('[data-remove-cat]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        const slug = btn.getAttribute('data-remove-cat');
        filterState.categories = filterState.categories.filter(function (s) { return s !== slug; });
        syncAllFilterInputs();
        applyAndRender(data, store, layout);
      });
    });

    const clearAllBtn = document.getElementById('chipsClearAllBtn');
    if (clearAllBtn) {
      clearAllBtn.addEventListener('click', function () {
        resetAllFilters(data, store, layout);
      });
    }
  }

  function renderBooksGrid(books, store, layout) {
    const countEl = document.getElementById('catalogResultCount');
    const gridEl = document.getElementById('catalogBooksGrid');
    const emptyEl = document.getElementById('catalogEmptyState');
    const paginationWrap = document.getElementById('catalogPaginationWrap');
    const reqLink = document.getElementById('emptyRequestLink');

    if (countEl) {
      countEl.textContent = 'মোট ' + store.toBnDigits(books.length) + 'টি বই পাওয়া গেছে';
    }

    if (!gridEl || !emptyEl) return;

    if (books.length === 0) {
      gridEl.innerHTML = '';
      if (paginationWrap) {
        paginationWrap.innerHTML = '';
        paginationWrap.classList.add('d-none');
      }
      emptyEl.classList.remove('d-none');
      if (reqLink) {
        reqLink.href = filterState.query
          ? 'request.html?title=' + encodeURIComponent(filterState.query)
          : 'request.html';
      }
      return;
    }

    emptyEl.classList.add('d-none');

    const totalBooks = books.length;
    const totalPages = Math.max(1, Math.ceil(totalBooks / PER_PAGE));
    if (filterState.page > totalPages) filterState.page = totalPages;
    if (filterState.page < 1) filterState.page = 1;

    const startIdx = (filterState.page - 1) * PER_PAGE;
    const endIdx = Math.min(startIdx + PER_PAGE, totalBooks);
    const pageBooks = books.slice(startIdx, endIdx);

    const borrowIds = new Set((store.getState().borrowCart || []).map(function (i) { return i.bookId; }));

    gridEl.innerHTML = pageBooks.map(function (book) {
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
        if (res.ok) renderBooksGrid(books, store, layout);
      });
    });

    if (paginationWrap) {
      if (totalPages <= 1) {
        paginationWrap.innerHTML = '';
        paginationWrap.classList.add('d-none');
      } else {
        let pageButtons = '';
        for (let p = 1; p <= totalPages; p++) {
          if (p === filterState.page) {
            pageButtons += '<li><span class="sphotik-page-btn is-active" aria-current="page">' + p + '</span></li>';
          } else {
            pageButtons += '<li><button type="button" class="sphotik-page-btn" data-catalog-page="' + p + '">' + p + '</button></li>';
          }
        }
        const prevBtn = filterState.page > 1
          ? '<button type="button" class="sphotik-page-btn" data-catalog-page="' + (filterState.page - 1) + '" aria-label="পূর্ববর্তী পৃষ্ঠা"><i class="bi bi-chevron-left" aria-hidden="true"></i><span class="d-none d-sm-inline">পূর্ববর্তী</span></button>'
          : '<span class="sphotik-page-btn is-disabled" aria-disabled="true"><i class="bi bi-chevron-left" aria-hidden="true"></i><span class="d-none d-sm-inline">পূর্ববর্তী</span></span>';
        const nextBtn = filterState.page < totalPages
          ? '<button type="button" class="sphotik-page-btn" data-catalog-page="' + (filterState.page + 1) + '" aria-label="পরবর্তী পৃষ্ঠা"><span class="d-none d-sm-inline">পরবর্তী</span><i class="bi bi-chevron-right" aria-hidden="true"></i></button>'
          : '<span class="sphotik-page-btn is-disabled" aria-disabled="true"><span class="d-none d-sm-inline">পরবর্তী</span><i class="bi bi-chevron-right" aria-hidden="true"></i></span>';

        paginationWrap.innerHTML =
          '<div class="small text-muted-ink">দেখানো হচ্ছে ' + (startIdx + 1) + '–' + endIdx + ' (মোট ' + totalBooks + 'টি বই)</div>' +
          '<ul class="sphotik-pagination mb-0">' +
            '<li>' + prevBtn + '</li>' +
            pageButtons +
            '<li>' + nextBtn + '</li>' +
          '</ul>';
        paginationWrap.classList.remove('d-none');

        paginationWrap.querySelectorAll('[data-catalog-page]').forEach(function (btn) {
          btn.addEventListener('click', function () {
            filterState.page = parseInt(btn.getAttribute('data-catalog-page'), 10) || 1;
            renderBooksGrid(books, store, layout);
            window.scrollTo({ top: 0, behavior: 'smooth' });
          });
        });
      }
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initCatalogPage);
  } else {
    initCatalogPage();
  }
})();
