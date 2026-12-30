/* ==========================================================================
   SPHOTIK (স্ফটিক) — Donor Leaderboard & Donated Books Modal (donate.html)
   Computes dynamic stats, renders filterable/sortable leaderboard (table on
   desktop, clean stacked cards on mobile), and opens #donorBooksModal with
   cover artwork for every donated book.
   ========================================================================== */

(function () {
  'use strict';

  const PER_PAGE = 10;

  const uiState = {
    query: '',
    district: 'all',
    sort: 'most_books', // 'most_books' | 'recent'
    page: 1
  };

  function initDonatePage() {
    const data = window.SphotikData;
    const store = window.SphotikStore;
    const layout = window.SphotikLayout;
    if (!data || !store || !layout) return;

    renderSummaryStats(data, store);
    populateDistrictFilter(data);
    bindFilterControls(data, store, layout);
    renderLeaderboard(data, store, layout);
  }

  function padRankBn(num, store) {
    const padded = num < 10 ? '0' + num : String(num);
    return store.toBnDigits(padded);
  }

  /* ------------------------------------------------------------------------
     1. Dynamic 3-Stat Summary Bar
     ------------------------------------------------------------------------ */
  function renderSummaryStats(data, store) {
    const totalDonors = data.DONORS.length;
    const totalBooks = data.DONORS.reduce(function (sum, d) {
      return sum + d.total_books;
    }, 0);
    const uniqueDistricts = new Set(data.DONORS.map(function (d) {
      return d.district_bn;
    }));

    const donorsEl = document.getElementById('statTotalDonors');
    const booksEl = document.getElementById('statTotalBooks');
    const districtsEl = document.getElementById('statTotalDistricts');
    const headerMetaEl = document.getElementById('donorHeaderMeta');

    if (donorsEl) donorsEl.textContent = store.toBnDigits(totalDonors) + ' জন';
    if (booksEl) booksEl.textContent = store.toBnDigits(totalBooks) + ' টি বই';
    if (districtsEl) districtsEl.textContent = store.toBnDigits(uniqueDistricts.size) + ' টি জেলা';
    if (headerMetaEl && totalDonors > 0) {
      headerMetaEl.textContent = store.toBnDigits(totalDonors) + ' জন দাতা · মোট ' + store.toBnDigits(totalBooks) + ' টি বই';
    }
  }

  /* ------------------------------------------------------------------------
     2. District Dropdown Filter (Active Districts Only)
     ------------------------------------------------------------------------ */
  function populateDistrictFilter(data) {
    const select = document.getElementById('donorDistrictFilter');
    if (!select) return;

    const districts = Array.from(new Set(data.DONORS.map(function (d) {
      return d.district_bn;
    })));

    districts.forEach(function (dist) {
      const opt = document.createElement('option');
      opt.value = dist;
      opt.textContent = dist;
      select.appendChild(opt);
    });
  }

  /* ------------------------------------------------------------------------
     3. Filter & Sort Event Listeners
     ------------------------------------------------------------------------ */
  function bindFilterControls(data, store, layout) {
    const searchInput = document.getElementById('donorSearchInput');
    const distSelect = document.getElementById('donorDistrictFilter');
    const sortSelect = document.getElementById('donorSortSelect');
    const resetBtn = document.getElementById('resetDonorFiltersBtn');

    if (searchInput) {
      searchInput.addEventListener('input', function () {
        uiState.query = searchInput.value.trim().toLowerCase();
        renderLeaderboard(data, store, layout);
      });
    }

    if (distSelect) {
      distSelect.addEventListener('change', function () {
        uiState.district = distSelect.value;
        renderLeaderboard(data, store, layout);
      });
    }

    if (sortSelect) {
      sortSelect.addEventListener('change', function () {
        uiState.sort = sortSelect.value;
        renderLeaderboard(data, store, layout);
      });
    }

    if (resetBtn) {
      resetBtn.addEventListener('click', function () {
        uiState.query = '';
        uiState.district = 'all';
        uiState.sort = 'most_books';
        if (searchInput) searchInput.value = '';
        if (distSelect) distSelect.value = 'all';
        if (sortSelect) sortSelect.value = 'most_books';
        renderLeaderboard(data, store, layout);
      });
    }
  }

  function getFilteredSortedDonors(data) {
    let list = data.DONORS.slice();

    if (uiState.district !== 'all') {
      list = list.filter(function (d) {
        return d.district_bn === uiState.district;
      });
    }

    if (uiState.query) {
      const q = uiState.query;
      list = list.filter(function (d) {
        const nameMatch = d.name_bn.toLowerCase().includes(q);
        const distMatch = d.district_bn.toLowerCase().includes(q);
        const bookMatch = d.donated_books.some(function (b) {
          return b.title_bn.toLowerCase().includes(q) || b.author_bn.toLowerCase().includes(q);
        });
        return nameMatch || distMatch || bookMatch;
      });
    }

    if (uiState.sort === 'recent') {
      list.sort(function (a, b) {
        const numA = parseInt(a.id.replace(/\D/g, ''), 10) || 0;
        const numB = parseInt(b.id.replace(/\D/g, ''), 10) || 0;
        return numB - numA;
      });
    } else {
      list.sort(function (a, b) {
        if (b.total_books !== a.total_books) return b.total_books - a.total_books;
        return b.total_value - a.total_value;
      });
    }

    return list;
  }

  /* ------------------------------------------------------------------------
     4. Render Desktop Table + Mobile Stacked Cards
     ------------------------------------------------------------------------ */
  function renderLeaderboard(data, store, layout) {
    const tbody = document.getElementById('donorTableBody');
    const desktopWrap = document.getElementById('donorDesktopWrap');
    const mobileList = document.getElementById('donorMobileList');
    const emptyState = document.getElementById('donorEmptyState');
    if (!tbody || !mobileList || !emptyState) return;

    const donors = getFilteredSortedDonors(data);
    const paginationWrap = document.getElementById('donorPaginationWrap');

    if (donors.length === 0) {
      tbody.innerHTML = '';
      mobileList.innerHTML = '';
      if (desktopWrap) {
        desktopWrap.classList.remove('d-md-block');
        desktopWrap.classList.add('d-none');
      }
      mobileList.classList.remove('d-flex');
      mobileList.classList.add('d-none');
      if (paginationWrap) {
        paginationWrap.innerHTML = '';
        paginationWrap.classList.add('d-none');
      }
      emptyState.classList.remove('d-none');
      return;
    }

    const totalDonors = donors.length;
    const totalPages = Math.max(1, Math.ceil(totalDonors / PER_PAGE));
    if (uiState.page > totalPages) uiState.page = totalPages;
    if (uiState.page < 1) uiState.page = 1;

    const startIdx = (uiState.page - 1) * PER_PAGE;
    const endIdx = Math.min(startIdx + PER_PAGE, totalDonors);
    const pageDonors = donors.slice(startIdx, endIdx);

    emptyState.classList.add('d-none');
    if (desktopWrap) {
      desktopWrap.classList.add('d-none', 'd-md-block');
    }
    mobileList.classList.remove('d-none');
    mobileList.classList.add('d-flex', 'd-md-none');

    // Desktop rows
    tbody.innerHTML = pageDonors.map(function (donor, idx) {
      const rank = startIdx + idx + 1;
      const rankStr = padRankBn(rank, store);
      const isTop = rank === 1 && uiState.sort === 'most_books' && donor.total_books > 0;
      const rankHtml = isTop
        ? '<span class="donor-rank-num is-top-1"><i class="bi bi-award-fill" aria-hidden="true"></i><span>' + rankStr + '</span></span>'
        : '<span class="donor-rank-num">' + rankStr + '</span>';
      const pillHtml = isTop
        ? '<span class="donor-top-tag">শীর্ষ দাতা</span>'
        : '';

      return (
        '<tr class="' + (isTop ? 'donor-row-top-1' : '') + '">' +
          '<td>' + rankHtml + '</td>' +
          '<td>' +
            '<div class="d-flex align-items-center flex-wrap gap-2">' +
              '<span class="fw-semibold text-ink">' + layout.escapeHtml(donor.name_bn) + '</span>' +
              pillHtml +
            '</div>' +
            '<div class="small text-muted-ink">' + layout.escapeHtml(donor.joined_date_bn) + '</div>' +
          '</td>' +
          '<td><span class="donor-location-text">' + layout.escapeHtml(donor.district_bn) + '</span></td>' +
          '<td>' +
            '<span class="fw-semibold text-ink">' + store.toBnDigits(donor.total_books) + ' টি বই</span>' +
          '</td>' +
          '<td class="text-end">' +
            '<button type="button" class="donor-view-btn" data-view-donor="' + layout.escapeHtml(donor.id) + '">' +
              '<span>ছবি দেখুন</span>' +
              '<i class="bi bi-arrow-right-short" aria-hidden="true"></i>' +
            '</button>' +
          '</td>' +
        '</tr>'
      );
    }).join('');

    // Mobile stacked cards
    mobileList.innerHTML = pageDonors.map(function (donor, idx) {
      const rank = startIdx + idx + 1;
      const rankStr = padRankBn(rank, store);
      const isTop = rank === 1 && uiState.sort === 'most_books' && donor.total_books > 0;
      const rankHtml = isTop
        ? '<span class="donor-rank-num is-top-1 flex-shrink-0"><i class="bi bi-award-fill" aria-hidden="true"></i><span>' + rankStr + '</span></span>'
        : '<span class="donor-rank-num flex-shrink-0">' + rankStr + '</span>';
      const pillHtml = isTop
        ? '<span class="donor-top-tag">শীর্ষ দাতা</span>'
        : '';

      return (
        '<article class="donor-mobile-card ' + (isTop ? 'is-top-1' : '') + '">' +
          '<div class="d-flex justify-content-between align-items-start gap-2 mb-2">' +
            '<div class="d-flex align-items-center gap-2 min-w-0">' +
              rankHtml +
              '<div class="min-w-0">' +
                '<div class="d-flex align-items-center flex-wrap gap-1">' +
                  '<span class="fw-semibold text-ink">' + layout.escapeHtml(donor.name_bn) + '</span>' +
                  pillHtml +
                '</div>' +
                '<div class="small text-muted-ink">' + layout.escapeHtml(donor.joined_date_bn) + ' · ' + layout.escapeHtml(donor.district_bn) + '</div>' +
              '</div>' +
            '</div>' +
          '</div>' +
          '<div class="d-flex align-items-center justify-content-between pt-2 border-top">' +
            '<span class="fw-semibold small text-ink">' + store.toBnDigits(donor.total_books) + ' টি বই প্রদান</span>' +
            '<button type="button" class="btn btn-sphotik-outline btn-sm" data-view-donor="' + layout.escapeHtml(donor.id) + '">' +
              'বইয়ের তালিকা দেখুন' +
            '</button>' +
          '</div>' +
        '</article>'
      );
    }).join('');

    // Render Pagination Bar (10 per page)
    if (paginationWrap) {
      if (totalPages <= 1) {
        paginationWrap.innerHTML = '';
        paginationWrap.classList.add('d-none');
      } else {
        let pageButtons = '';
        for (let p = 1; p <= totalPages; p++) {
          if (p === uiState.page) {
            pageButtons += '<li><span class="sphotik-page-btn is-active" aria-current="page">' + p + '</span></li>';
          } else {
            pageButtons += '<li><button type="button" class="sphotik-page-btn" data-donor-page="' + p + '">' + p + '</button></li>';
          }
        }
        const prevBtn = uiState.page > 1
          ? '<button type="button" class="sphotik-page-btn" data-donor-page="' + (uiState.page - 1) + '" aria-label="পূর্ববর্তী পৃষ্ঠা"><i class="bi bi-chevron-left" aria-hidden="true"></i><span class="d-none d-sm-inline">পূর্ববর্তী</span></button>'
          : '<span class="sphotik-page-btn is-disabled" aria-disabled="true"><i class="bi bi-chevron-left" aria-hidden="true"></i><span class="d-none d-sm-inline">পূর্ববর্তী</span></span>';
        const nextBtn = uiState.page < totalPages
          ? '<button type="button" class="sphotik-page-btn" data-donor-page="' + (uiState.page + 1) + '" aria-label="পরবর্তী পৃষ্ঠা"><span class="d-none d-sm-inline">পরবর্তী</span><i class="bi bi-chevron-right" aria-hidden="true"></i></button>'
          : '<span class="sphotik-page-btn is-disabled" aria-disabled="true"><span class="d-none d-sm-inline">পরবর্তী</span><i class="bi bi-chevron-right" aria-hidden="true"></i></span>';

        paginationWrap.innerHTML =
          '<div class="small text-muted-ink">দেখানো হচ্ছে ' + (startIdx + 1) + '–' + endIdx + ' (মোট ' + totalDonors + ' জন)</div>' +
          '<ul class="sphotik-pagination mb-0">' +
            '<li>' + prevBtn + '</li>' +
            pageButtons +
            '<li>' + nextBtn + '</li>' +
          '</ul>';
        paginationWrap.classList.remove('d-none');

        paginationWrap.querySelectorAll('[data-donor-page]').forEach(function (btn) {
          btn.addEventListener('click', function () {
            uiState.page = parseInt(btn.getAttribute('data-donor-page'), 10) || 1;
            renderLeaderboard(data, store, layout);
            window.scrollTo({ top: 0, behavior: 'smooth' });
          });
        });
      }
    }

    // Bind modal triggers
    document.querySelectorAll('[data-view-donor]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        const donorId = btn.getAttribute('data-view-donor');
        const donor = data.DONORS.find(function (d) { return d.id === donorId; });
        if (donor) openDonorBooksModal(donor, store, layout);
      });
    });
  }

  /* ------------------------------------------------------------------------
     5. Donated Books Modal (#donorBooksModal)
     ------------------------------------------------------------------------ */
  function openDonorBooksModal(donor, store, layout) {
    const titleEl = document.getElementById('donorBooksModalTitle');
    const metaEl = document.getElementById('donorBooksModalMeta');
    const gridEl = document.getElementById('donorBooksModalGrid');
    const modalEl = document.getElementById('donorBooksModal');
    if (!modalEl || !gridEl) return;

    if (titleEl) {
      titleEl.textContent = donor.name_bn;
    }

    if (metaEl) {
      metaEl.innerHTML =
        '<span class="sphotik-badge badge-neutral me-2">' + layout.escapeHtml(donor.district_bn) + '</span>' +
        '<span>মোট <strong>' + store.toBnDigits(donor.total_books) + ' টি বই</strong> প্রদান করেছেন</span>';
    }

    gridEl.innerHTML = donor.donated_books.map(function (book) {
      const condBadgeClass = book.condition_bn === 'নতুনের মতো' ? 'badge-sage' : 'badge-neutral';
      return (
        '<div class="col">' +
          '<article class="book-card p-2 h-100">' +
            '<div class="book-cover-frame mb-2">' +
              layout.renderBookCover(book, { size: 'sm' }) +
            '</div>' +
            '<div class="font-serif-bn fw-semibold small text-ink mb-1" style="line-height: 1.38;">' +
              layout.escapeHtml(book.title_bn) +
            '</div>' +
            '<div class="small text-muted-ink mb-2" style="font-size: 0.78rem;">' +
              layout.escapeHtml(book.author_bn) +
            '</div>' +
            '<div class="mt-auto pt-2 border-top d-flex flex-column gap-1">' +
              '<div><span class="sphotik-badge ' + condBadgeClass + '" style="font-size: 0.7rem;">' +
                layout.escapeHtml(book.condition_bn) +
              '</span></div>' +
              '<div class="text-muted-ink" style="font-size: 0.74rem;">প্রদান: ' +
                layout.escapeHtml(book.donated_date_bn) +
              '</div>' +
            '</div>' +
          '</article>' +
        '</div>'
      );
    }).join('');

    if (window.bootstrap && window.bootstrap.Modal) {
      const modal = window.bootstrap.Modal.getOrCreateInstance(modalEl);
      modal.show();
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initDonatePage);
  } else {
    initDonatePage();
  }
})();
