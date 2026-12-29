/* ==========================================================================
   SPHOTIK (স্ফটিক) — Live Masthead Bangla/Banglish/English Search Dropdown
   Fetches /api/search/?q=... with light debouncing across desktop & mobile.
   ========================================================================== */

(function () {
  'use strict';

  function escapeHtml(str) {
    return String(str === null || str === undefined ? '' : str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function renderMiniCover(item) {
    if (item.cover_url) {
      return '<img src="' + escapeHtml(item.cover_url) + '" alt="' + escapeHtml(item.title_bn) + '" style="width:100%;height:100%;object-fit:cover;display:block;">';
    }
    return (
      '<div class="book-cover-art book-cover-art-sm ' + escapeHtml(item.cover_palette || 'cover-forest') + '" style="padding: 4px 3px 4px 5px;">' +
        '<div style="font-family: var(--font-serif-bn); font-size: 7px; line-height: 1.25; font-weight: 600; overflow: hidden; display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; position: relative; z-index: 1;">' +
          escapeHtml(item.title_bn) +
        '</div>' +
      '</div>'
    );
  }

  function renderResults(dropdown, query, results) {
    if (!results || results.length === 0) {
      dropdown.innerHTML =
        '<div class="p-3 text-center small text-muted-ink">' +
          '<div class="mb-2">“' + escapeHtml(query) + '” নামে কোনো বই পাওয়া যায়নি।</div>' +
          '<a href="/request/?title=' + encodeURIComponent(query) + '" class="text-brand fw-medium">' +
            'নতুন বইয়ের অনুরোধ করুন <i class="bi bi-arrow-right-short" aria-hidden="true"></i>' +
          '</a>' +
        '</div>';
      dropdown.classList.remove('d-none');
      return;
    }

    var rowsHtml = results.map(function (item) {
      var avail = item.is_available;
      return (
        '<a href="' + escapeHtml(item.url) + '" class="sphotik-search-item" role="option">' +
          '<div class="sphotik-search-thumb">' + renderMiniCover(item) + '</div>' +
          '<div class="flex-grow-1 min-w-0">' +
            '<div class="small fw-semibold text-truncate">' + escapeHtml(item.title_bn) + '</div>' +
            '<div class="small text-muted-ink text-truncate">' + escapeHtml(item.author_bn) + '</div>' +
            '<div class="d-flex align-items-center gap-2 mt-1" style="font-size: 0.76rem;">' +
              '<span class="fw-semibold text-ink">' + escapeHtml(item.mrp_bn) + '</span>' +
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

    var footerHtml =
      '<a href="/catalog/?q=' + encodeURIComponent(query) + '" class="sphotik-search-footer">' +
        '<span>সব ফলাফল দেখুন</span>' +
        '<i class="bi bi-arrow-right" aria-hidden="true"></i>' +
      '</a>';

    dropdown.innerHTML = rowsHtml + footerHtml;
    dropdown.classList.remove('d-none');
  }

  function initMastheadSearch() {
    var boxes = document.querySelectorAll('[data-search-box]');
    boxes.forEach(function (box) {
      var input = box.querySelector('[data-search-input]');
      var dropdown = box.querySelector('[data-search-dropdown]');
      if (!input || !dropdown) return;

      var timer = null;
      var requestSeq = 0;

      function performSearch() {
        var query = (input.value || '').trim();
        if (!query) {
          dropdown.innerHTML = '';
          dropdown.classList.add('d-none');
          return;
        }
        var seq = ++requestSeq;
        fetch('/api/search/?q=' + encodeURIComponent(query) + '&limit=6', {
          headers: { 'X-Requested-With': 'XMLHttpRequest' }
        })
          .then(function (r) { return r.json(); })
          .then(function (payload) {
            if (seq !== requestSeq) return;
            renderResults(dropdown, query, payload.results || []);
          })
          .catch(function () {});
      }

      input.addEventListener('input', function () {
        clearTimeout(timer);
        timer = setTimeout(performSearch, 160);
      });

      input.addEventListener('focus', function () {
        if ((input.value || '').trim()) performSearch();
      });

      var submitBtn = box.querySelector('[data-search-submit]');
      if (submitBtn) {
        submitBtn.addEventListener('click', function () {
          var val = (input.value || '').trim();
          if (val) {
            window.location.href = '/catalog/?q=' + encodeURIComponent(val);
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
          var val = (input.value || '').trim();
          if (val) {
            e.preventDefault();
            window.location.href = '/catalog/?q=' + encodeURIComponent(val);
          }
        }
      });
    });

    document.addEventListener('click', function (e) {
      boxes.forEach(function (box) {
        if (!box.contains(e.target)) {
          var dd = box.querySelector('[data-search-dropdown]');
          if (dd) dd.classList.add('d-none');
        }
      });
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initMastheadSearch);
  } else {
    initMastheadSearch();
  }
})();
