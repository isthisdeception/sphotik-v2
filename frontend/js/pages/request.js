/* ==========================================================================
   SPHOTIK (স্ফটিক) — Book Request Controller (request.html)
   Live Bangla / Banglish / English duplicate check against catalog books,
   URL ?title=... prefill, and persistent submitted requests list via store.js.
   ========================================================================== */

(function () {
  'use strict';

  function initRequestPage() {
    const store = window.SphotikStore;
    const layout = window.SphotikLayout;
    if (!store || !layout) return;

    const titleInput = document.getElementById('reqBookTitle');
    const form = document.getElementById('bookRequestForm');

    // Prefill from ?title=... if navigated from empty search/catalog state
    const params = new URLSearchParams(window.location.search);
    const prefillTitle = params.get('title');
    if (prefillTitle && titleInput) {
      titleInput.value = prefillTitle.trim();
      runDuplicateCheck(titleInput.value, store, layout);
    }

    if (titleInput) {
      titleInput.addEventListener('input', function () {
        runDuplicateCheck(titleInput.value, store, layout);
      });
    }

    if (form) {
      form.addEventListener('submit', function (e) {
        e.preventDefault();
        handleSubmit(store, layout);
      });
    }

    renderRequestsList(store, layout);
    store.subscribe(function () {
      renderRequestsList(store, layout);
    });
  }

  /* ------------------------------------------------------------------------
     Live Catalog Duplicate Detection (Bangla / English / Banglish)
     ------------------------------------------------------------------------ */
  function runDuplicateCheck(rawTitle, store, layout) {
    const box = document.getElementById('duplicateCheckBox');
    if (!box) return;

    const query = String(rawTitle || '').trim();
    if (query.length < 2) {
      box.innerHTML = '';
      box.classList.add('d-none');
      return;
    }

    const matches = store.searchBooks(query, { limit: 3 });
    if (matches.length === 0) {
      box.innerHTML = '';
      box.classList.add('d-none');
      return;
    }

    const linksHtml = matches.map(function (book) {
      const avail = book.available_copies > 0;
      return (
        '<a href="book.html?id=' + encodeURIComponent(book.id) + '" class="d-flex align-items-center justify-content-between gap-2 py-2 border-top text-decoration-none">' +
          '<span class="min-w-0">' +
            '<strong class="d-block small text-ink text-truncate">' + layout.escapeHtml(book.title_bn) + '</strong>' +
            '<span class="small text-muted-ink">' + layout.escapeHtml(book.author_bn) + ' · ' + store.formatBDT(book.mrp) + '</span>' +
          '</span>' +
          '<span class="small fw-medium text-brand flex-shrink-0">' +
            (avail ? 'বইটি দেখুন' : 'ধারে আছে · দেখুন') +
            ' <i class="bi bi-arrow-right-short" aria-hidden="true"></i>' +
          '</span>' +
        '</a>'
      );
    }).join('');

    box.innerHTML =
      '<div class="sphotik-notice py-2 px-3">' +
        '<div class="small fw-semibold mb-1">' +
          '<i class="bi bi-info-circle me-1" aria-hidden="true"></i>' +
          'এই বইটি ইতিমধ্যেই স্ফটিক পাঠাগারের তালিকায় রয়েছে:' +
        '</div>' +
        linksHtml +
      '</div>';
    box.classList.remove('d-none');
  }

  function handleSubmit(store, layout) {
    const titleInput = document.getElementById('reqBookTitle');
    const authorInput = document.getElementById('reqBookAuthor');
    const pubInput = document.getElementById('reqBookPublisher');
    const noteInput = document.getElementById('reqBookNote');
    const errEl = document.getElementById('reqFormError');

    const title = (titleInput.value || '').trim();
    const author = (authorInput.value || '').trim();
    const publisher = (pubInput.value || '').trim();
    const note = (noteInput.value || '').trim();

    if (!title || !author) {
      if (errEl) {
        errEl.textContent = 'অনুগ্রহ করে বইয়ের নাম এবং লেখকের নাম লিখুন।';
        errEl.classList.remove('d-none');
      }
      return;
    }

    if (errEl) errEl.classList.add('d-none');

    store.addBookRequest({
      title_bn: title,
      author_bn: author,
      publisher_bn: publisher,
      note_bn: note
    });

    titleInput.value = '';
    authorInput.value = '';
    pubInput.value = '';
    noteInput.value = '';
    runDuplicateCheck('', store, layout);

    layout.showToast('আপনার বইয়ের অনুরোধটি সফলভাবে জমা হয়েছে।', 'success');
  }

  function renderRequestsList(store, layout) {
    const listEl = document.getElementById('submittedRequestsList');
    const countEl = document.getElementById('submittedRequestsCount');
    if (!listEl) return;

    const requests = store.getState().bookRequests || [];
    if (countEl) {
      countEl.textContent = 'মোট ' + store.toBnDigits(requests.length) + ' টি অনুরোধ';
    }

    if (requests.length === 0) {
      listEl.innerHTML =
        '<div class="sphotik-card p-4 text-center small text-muted-ink">' +
          'এখনো কোনো বইয়ের অনুরোধ জমা দেওয়া হয়নি।' +
        '</div>';
      return;
    }

    listEl.innerHTML = requests.map(function (req) {
      return (
        '<article class="sphotik-card p-3">' +
          '<div class="d-flex justify-content-between align-items-start gap-2 mb-1">' +
            '<div>' +
              '<h3 class="h6 mb-0">' + layout.escapeHtml(req.title_bn) + '</h3>' +
              '<div class="small text-muted-ink">' +
                layout.escapeHtml(req.author_bn) +
                (req.publisher_bn ? ' · ' + layout.escapeHtml(req.publisher_bn) : '') +
              '</div>' +
            '</div>' +
            '<span class="sphotik-badge badge-sage">' + layout.escapeHtml(req.status_bn || 'অনুরোধ গৃহীত') + '</span>' +
          '</div>' +
          (req.note_bn ? '<p class="small text-muted-ink mb-2 mt-2">' + layout.escapeHtml(req.note_bn) + '</p>' : '') +
          '<div class="small text-muted-ink" style="font-size: 0.76rem;">জমা: ' + layout.escapeHtml(req.created_at_bn || 'আজ') + '</div>' +
        '</article>'
      );
    }).join('');
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initRequestPage);
  } else {
    initRequestPage();
  }
})();
