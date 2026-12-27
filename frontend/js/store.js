/* ==========================================================================
   SPHOTIK (স্ফটিক) — Client State Store, Bangla Formatters & Fuzzy Search
   localStorage-backed state management for all frontend prototype flows.
   ========================================================================== */

(function (global) {
  'use strict';

  const STORAGE_KEY = 'sphotik_v2_state_v1';
  const BN_DIGITS = ['০', '১', '২', '৩', '৪', '৫', '৬', '৭', '৮', '৯'];
  const EN_DIGITS_MAP = {
    '০': '0', '১': '1', '২': '2', '৩': '3', '৪': '4',
    '৫': '5', '৬': '6', '৭': '7', '৮': '8', '৯': '9'
  };

  function getData() {
    if (global.SphotikData) return global.SphotikData;
    if (typeof require === 'function') {
      return require('./mock-data.js');
    }
    throw new Error('SphotikData (mock-data.js) must be loaded before store.js');
  }

  function deepClone(obj) {
    return JSON.parse(JSON.stringify(obj));
  }

  /* ------------------------------------------------------------------------
     1. Digit & Currency Formatters (English numerals 0-9 everywhere)
     ------------------------------------------------------------------------ */
  function toEnDigits(input) {
    if (input === null || input === undefined) return '';
    return String(input).replace(/[০-৯]/g, function (ch) {
      return EN_DIGITS_MAP[ch] || ch;
    });
  }

  function toBnDigits(input) {
    return toEnDigits(input);
  }

  function formatNumberBn(num) {
    const n = Number(num);
    if (!Number.isFinite(n)) return toEnDigits(num);
    const isNeg = n < 0;
    const abs = Math.abs(Math.round(n));
    // Bangladeshi / South Asian comma grouping (e.g. 1,500 | 1,25,000)
    const formatted = abs.toLocaleString('en-IN');
    return (isNeg ? '-' : '') + formatted;
  }

  function formatBDT(amount) {
    return '৳' + formatNumberBn(amount);
  }

  /* ------------------------------------------------------------------------
     2. Bangla + Banglish + English Fuzzy Search Helper
     ------------------------------------------------------------------------ */
  function normalizeLatinPhonetic(str) {
    return str
      .toLowerCase()
      .replace(/ph/g, 'f')
      .replace(/bh/g, 'v')
      .replace(/sh/g, 's')
      .replace(/ch/g, 'c')
      .replace(/kh/g, 'k')
      .replace(/gh/g, 'g')
      .replace(/th/g, 't')
      .replace(/dh/g, 'd')
      .replace(/ee/g, 'i')
      .replace(/oo/g, 'u')
      .replace(/ou/g, 'o')
      .replace(/y/g, 'i')
      .replace(/w/g, 'o')
      .replace(/(.)\1+/g, '$1')
      .replace(/[^a-z0-9\s]/g, ' ')
      .replace(/\s+/g, ' ')
      .trim();
  }

  function normalizeText(str) {
    return toEnDigits(String(str || ''))
      .toLowerCase()
      .replace(/[.,/#!$%^&*;:{}=\-_`~()'"।?!]/g, ' ')
      .replace(/\s+/g, ' ')
      .trim();
  }

  // Lightweight bounded Levenshtein distance for small typo resilience
  function editDistance(a, b) {
    if (a === b) return 0;
    if (!a.length) return b.length;
    if (!b.length) return a.length;
    if (Math.abs(a.length - b.length) > 2) return 3;

    const prev = new Array(b.length + 1);
    const curr = new Array(b.length + 1);
    for (let j = 0; j <= b.length; j++) prev[j] = j;

    for (let i = 1; i <= a.length; i++) {
      curr[0] = i;
      for (let j = 1; j <= b.length; j++) {
        const cost = a[i - 1] === b[j - 1] ? 0 : 1;
        curr[j] = Math.min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost);
      }
      for (let j = 0; j <= b.length; j++) prev[j] = curr[j];
    }
    return prev[b.length];
  }

  function scoreBookMatch(book, rawQuery) {
    const q = normalizeText(rawQuery);
    if (!q) return 1;

    const qPhonetic = normalizeLatinPhonetic(q);
    const tokens = q.split(' ').filter(Boolean);
    const phoneticTokens = qPhonetic ? qPhonetic.split(' ').filter(Boolean) : [];

    const titleBn = normalizeText(book.title_bn);
    const authorBn = normalizeText(book.author_bn);
    const categoryBn = normalizeText(book.category_bn);
    const publisherBn = normalizeText(book.publisher_bn || '');

    const titleBanglishList = Array.isArray(book.title_banglish)
      ? book.title_banglish
      : [book.title_banglish || ''];
    const authorBanglishList = Array.isArray(book.author_banglish)
      ? book.author_banglish
      : [book.author_banglish || ''];

    let score = 0;

    // 1. Direct Bangla / Digit title matches (highest priority)
    if (titleBn === q) score += 120;
    else if (titleBn.startsWith(q)) score += 95;
    else if (titleBn.includes(q)) score += 75;

    // 2. Direct Bangla author & category matches
    if (authorBn === q) score += 90;
    else if (authorBn.startsWith(q)) score += 72;
    else if (authorBn.includes(q)) score += 58;

    if (categoryBn.includes(q)) score += 35;
    if (publisherBn.includes(q)) score += 20;

    // 3. Direct & Phonetic Banglish/English title matches
    for (let i = 0; i < titleBanglishList.length; i++) {
      const variant = normalizeText(titleBanglishList[i]);
      const variantPh = normalizeLatinPhonetic(variant);
      if (variant === q) score = Math.max(score, 115);
      else if (variant.startsWith(q)) score = Math.max(score, 90);
      else if (variant.includes(q)) score = Math.max(score, 72);
      else if (qPhonetic && variantPh.startsWith(qPhonetic)) score = Math.max(score, 80);
      else if (qPhonetic && variantPh.includes(qPhonetic)) score = Math.max(score, 64);
    }

    // 4. Direct & Phonetic Banglish/English author matches
    for (let i = 0; i < authorBanglishList.length; i++) {
      const variant = normalizeText(authorBanglishList[i]);
      const variantPh = normalizeLatinPhonetic(variant);
      if (variant === q) score = Math.max(score, 95);
      else if (variant.startsWith(q)) score = Math.max(score, 76);
      else if (variant.includes(q)) score = Math.max(score, 60);
      else if (qPhonetic && variantPh.startsWith(qPhonetic)) score = Math.max(score, 68);
      else if (qPhonetic && variantPh.includes(qPhonetic)) score = Math.max(score, 54);
    }

    // 5. Multi-word token & typo-tolerant matching across all searchable fields
    if (score === 0 && (tokens.length > 0 || phoneticTokens.length > 0)) {
      const haystackRaw = [titleBn, authorBn, categoryBn]
        .concat(titleBanglishList.map(normalizeText))
        .concat(authorBanglishList.map(normalizeText))
        .join(' ');
      const haystackPh = normalizeLatinPhonetic(haystackRaw);
      const haystackWords = haystackPh ? haystackPh.split(' ') : [];

      let matchedCount = 0;
      for (let t = 0; t < tokens.length; t++) {
        const tok = tokens[t];
        const tokPh = normalizeLatinPhonetic(tok);
        if (haystackRaw.includes(tok) || (tokPh && haystackPh.includes(tokPh))) {
          matchedCount += 1;
        } else if (tokPh && tokPh.length >= 4) {
          const fuzzyHit = haystackWords.some(function (w) {
            return w.length >= 4 && editDistance(tokPh, w) <= 1;
          });
          if (fuzzyHit) matchedCount += 0.8;
        }
      }

      if (matchedCount > 0 && matchedCount >= tokens.length * 0.65) {
        score = Math.round(45 * (matchedCount / tokens.length));
      }
    }

    return score;
  }

  function searchBooks(query, options) {
    const data = getData();
    const opts = options || {};
    const q = String(query || '').trim();
    let pool = data.BOOKS.slice();

    if (opts.category && opts.category !== 'all') {
      pool = pool.filter(function (b) {
        return b.category_slug === opts.category;
      });
    }
    if (opts.availableOnly) {
      pool = pool.filter(function (b) {
        return b.available_copies > 0;
      });
    }
    if (opts.buyableOnly) {
      pool = pool.filter(function (b) {
        return b.can_buy_new === true;
      });
    }

    if (!q) {
      return opts.limit ? pool.slice(0, opts.limit) : pool;
    }

    const ranked = [];
    for (let i = 0; i < pool.length; i++) {
      const s = scoreBookMatch(pool[i], q);
      if (s > 0) {
        ranked.push({ book: pool[i], score: s });
      }
    }

    ranked.sort(function (a, b) {
      if (b.score !== a.score) return b.score - a.score;
      return a.book.id - b.book.id;
    });

    const results = ranked.map(function (item) {
      return item.book;
    });
    return opts.limit ? results.slice(0, opts.limit) : results;
  }

  /* ------------------------------------------------------------------------
     3. localStorage-Backed State Management
     ------------------------------------------------------------------------ */
  function normalizePersonaKey(persona) {
    if (persona === 'active' || persona === 'active_member') return 'active';
    if (persona === 'pending' || persona === 'pending_member') return 'pending';
    return 'guest';
  }

  function getPersonaSeed(personaKey) {
    const data = getData();
    const p = normalizePersonaKey(personaKey);
    if (p === 'active') return deepClone(data.MOCK_USERS.active_member);
    if (p === 'pending') return deepClone(data.MOCK_USERS.pending_member);
    return deepClone(data.MOCK_USERS.guest);
  }

  function buildInitialState(personaKey) {
    const p = normalizePersonaKey(personaKey || 'active');
    const seed = getPersonaSeed(p);
    return {
      currentPersona: p,
      profile: {
        name_bn: seed.name_bn,
        email: seed.email,
        phone: seed.phone,
        district_bn: seed.district_bn
      },
      membership: seed.membership,
      borrowCart: [], // [{ bookId, addedAt }]
      buyCart: [],    // [{ bookId, qty, addedAt }]
      savedBookIds: seed.savedBookIds || [],
      activeLoan: seed.activeLoan || null,
      loanHistory: seed.loanHistory || [],
      purchasedHistory: seed.purchasedHistory || [],
      membershipApplication: seed.membershipApplication || null,
      addresses: seed.addresses || [],
      bookRequests: [
        {
          id: 'REQ-1',
          title_bn: 'দিবারাত্রির কাব্য',
          author_bn: 'মানিক বন্দ্যোপাধ্যায়',
          publisher_bn: 'ঐতিহ্য',
          note_bn: 'অনেক দিন ধরে খুঁজছি, লাইব্রেরিতে যুক্ত হলে খুব উপকার হতো।',
          created_at_bn: '19 ডিসেম্বর 2026',
          status_bn: 'তালিকাভুক্ত'
        }
      ]
    };
  }

  // Fallback in-memory storage when running outside browser (e.g. Node tests)
  let memoryStorage = {};
  function getStorage() {
    try {
      if (typeof global.localStorage !== 'undefined' && global.localStorage !== null) {
        return global.localStorage;
      }
    } catch (_) {
      // Ignore restricted storage environments
    }
    return {
      getItem: function (k) {
        return Object.prototype.hasOwnProperty.call(memoryStorage, k) ? memoryStorage[k] : null;
      },
      setItem: function (k, v) {
        memoryStorage[k] = String(v);
      },
      removeItem: function (k) {
        delete memoryStorage[k];
      }
    };
  }

  let state = null;
  const listeners = [];
  state = loadState();

  function loadState() {
    const storage = getStorage();
    try {
      const raw = storage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (parsed && typeof parsed === 'object' && parsed.currentPersona) {
          return parsed;
        }
      }
    } catch (_) {
      // Fall back to fresh seed
    }
    const fresh = buildInitialState('active');
    saveState(fresh);
    return fresh;
  }

  function saveState(nextState) {
    state = nextState;
    try {
      getStorage().setItem(STORAGE_KEY, JSON.stringify(state));
    } catch (_) {
      // Ignore quota errors
    }
    for (let i = 0; i < listeners.length; i++) {
      try {
        listeners[i](state);
      } catch (_) {
        // Isolate listener failures
      }
    }
  }

  function subscribe(fn) {
    if (typeof fn === 'function') listeners.push(fn);
    return function unsubscribe() {
      const idx = listeners.indexOf(fn);
      if (idx !== -1) listeners.splice(idx, 1);
    };
  }

  function getState() {
    return state;
  }

  function getBookById(bookOrId) {
    if (!bookOrId) return null;
    if (typeof bookOrId === 'object' && bookOrId.id) return bookOrId;
    const id = Number(bookOrId);
    return getData().BOOKS.find(function (b) {
      return b.id === id;
    }) || null;
  }

  /* ------------------------------------------------------------------------
     4. Persona & Membership Helpers
     ------------------------------------------------------------------------ */
  function setPersona(personaKey) {
    const p = normalizePersonaKey(personaKey);
    const preservedRequests = state.bookRequests || [];
    const next = buildInitialState(p);
    next.bookRequests = preservedRequests;
    saveState(next);
    return next;
  }

  function resetDemoData(personaKey) {
    const next = buildInitialState(personaKey || state.currentPersona || 'active');
    saveState(next);
    return next;
  }

  function isGuest() {
    return state.currentPersona === 'guest';
  }

  function isPending() {
    return state.currentPersona === 'pending';
  }

  function isActiveMember() {
    return state.currentPersona === 'active';
  }

  function getCurrentUser() {
    const rules = getData().BUSINESS_RULES;
    const membership = state.membership;
    const borrowLimit = membership
      ? Math.min(Number(membership.borrow_limit_bdt) || 0, rules.MAX_BORROW_VALUE_BDT)
      : 0;
    const maxBooks = membership
      ? Math.min(Number(membership.max_books) || rules.MAX_BORROW_BOOKS, rules.MAX_BORROW_BOOKS)
      : 0;

    return {
      persona: state.currentPersona,
      logged_in: state.currentPersona !== 'guest',
      name_bn: state.profile.name_bn,
      email: state.profile.email,
      phone: state.profile.phone,
      district_bn: state.profile.district_bn,
      membership: membership,
      borrowLimitBDT: borrowLimit,
      maxBorrowBooks: maxBooks,
      stats: {
        lifetime_borrowed: (state.loanHistory ? state.loanHistory.length : 0) +
          (state.activeLoan && state.activeLoan.books ? state.activeLoan.books.length : 0),
        currently_held: state.activeLoan && state.activeLoan.books ? state.activeLoan.books.length : 0,
        total_purchased_new: state.purchasedHistory ? state.purchasedHistory.length : 0
      }
    };
  }

  /* ------------------------------------------------------------------------
     5. Strict Cart Limit Validators & Cart Actions
     ------------------------------------------------------------------------ */
  function getBorrowCartBooks() {
    return state.borrowCart
      .map(function (entry) {
        return getBookById(entry.bookId);
      })
      .filter(Boolean);
  }

  function getBuyCartItems() {
    return state.buyCart
      .map(function (entry) {
        const book = getBookById(entry.bookId);
        if (!book) return null;
        return {
          book: book,
          qty: entry.qty || 1,
          subtotal: book.sale_price * (entry.qty || 1)
        };
      })
      .filter(Boolean);
  }

  function getBorrowCartMetrics() {
    const user = getCurrentUser();
    const rules = getData().BUSINESS_RULES;
    const books = getBorrowCartBooks();
    const count = books.length;
    const totalValue = books.reduce(function (sum, b) {
      return sum + b.mrp;
    }, 0);
    const maxBooks = user.maxBorrowBooks || rules.MAX_BORROW_BOOKS;
    const limitBDT = user.borrowLimitBDT || 0;

    return {
      count: count,
      totalValue: totalValue,
      maxBooks: maxBooks,
      limitBDT: limitBDT,
      remainingBooks: Math.max(0, maxBooks - count),
      remainingBDT: Math.max(0, limitBDT - totalValue)
    };
  }

  function getCartTotalCount() {
    const borrowCount = state.borrowCart.length;
    const buyCount = state.buyCart.reduce(function (sum, item) {
      return sum + (item.qty || 1);
    }, 0);
    return borrowCount + buyCount;
  }

  function canAddBorrowBook(bookOrId) {
    const book = getBookById(bookOrId);
    if (!book) {
      return { ok: false, code: 'NOT_FOUND', reason_bn: 'বইটি খুঁজে পাওয়া যায়নি।' };
    }
    if (isGuest()) {
      return {
        ok: false,
        code: 'LOGIN_REQUIRED',
        reason_bn: 'বই ধার নিতে হলে আগে লগইন করে স্ফটিক-এর সদস্য হতে হবে।'
      };
    }
    if (isPending()) {
      return {
        ok: false,
        code: 'MEMBERSHIP_PENDING',
        reason_bn: 'আপনার সদস্যপদের আবেদনটি অ্যাডমিন যাচাইকরণ অপেক্ষমাণ রয়েছে। সক্রিয় হলেই বই ধার নিতে পারবেন।'
      };
    }
    if (book.available_copies <= 0) {
      return {
        ok: false,
        code: 'UNAVAILABLE',
        reason_bn: 'এই বইটির কোনো কপি বর্তমানে লাইব্রেরিতে নেই — এখন ধারে আছে।'
      };
    }
    const activeLoan = state.activeLoan;
    if (activeLoan && activeLoan.status !== 'completed' && Array.isArray(activeLoan.books) && activeLoan.books.length > 0) {
      return {
        ok: false,
        code: 'RETURN_EXISTING_LOAN_FIRST',
        reason_bn: 'আপনার কাছে বর্তমানে ধারের বই রয়েছে। আগের বইগুলো লাইব্রেরিতে ফেরত না দেওয়া পর্যন্ত নতুন করে আর বই ধার নেওয়া যাবে না।'
      };
    }

    const alreadyInCart = state.borrowCart.some(function (item) {
      return item.bookId === book.id;
    });
    if (alreadyInCart) {
      return {
        ok: false,
        code: 'ALREADY_IN_CART',
        reason_bn: 'এই বইটি ইতিমধ্যেই আপনার ধারের তালিকায় যুক্ত আছে।'
      };
    }

    const metrics = getBorrowCartMetrics();
    if (metrics.count + 1 > metrics.maxBooks) {
      return {
        ok: false,
        code: 'MAX_BOOKS_REACHED',
        reason_bn: 'একসাথে সর্বোচ্চ ' + toBnDigits(metrics.maxBooks) + 'টি বই ধার নেওয়া যাবে।'
      };
    }
    if (metrics.totalValue + book.mrp > metrics.limitBDT) {
      return {
        ok: false,
        code: 'LIMIT_EXCEEDED',
        reason_bn:
          'এই বইটি (' + formatBDT(book.mrp) + ') যোগ করলে আপনার ধারের সীমা (' +
          formatBDT(metrics.limitBDT) + ') অতিক্রম করবে। অবশিষ্ট সীমা: ' +
          formatBDT(metrics.remainingBDT) + '।'
      };
    }

    return { ok: true, code: 'OK', reason_bn: '' };
  }

  function canAddBuyBook(bookOrId) {
    const book = getBookById(bookOrId);
    if (!book) {
      return { ok: false, code: 'NOT_FOUND', reason_bn: 'বইটি খুঁজে পাওয়া যায়নি।' };
    }
    if (!book.can_buy_new) {
      return {
        ok: false,
        code: 'NOT_FOR_SALE',
        reason_bn: 'এই বইটির নতুন কপি বর্তমানে বিক্রয়ের জন্য উপলব্ধ নয়।'
      };
    }
    if (isGuest()) {
      return {
        ok: false,
        code: 'LOGIN_REQUIRED',
        reason_bn: 'ডিসকাউন্টে নতুন বই কেনার সুবিধা কেবল সক্রিয় সদস্যদের জন্য। আগে লগইন করে সদস্য হোন।'
      };
    }
    if (isPending()) {
      return {
        ok: false,
        code: 'MEMBERSHIP_PENDING',
        reason_bn: 'আপনার সদস্যপদ সক্রিয় হলেই ধারের বইয়ের সাথে ডিসকাউন্টে নতুন কপি কিনতে পারবেন।'
      };
    }

    const hasBorrowOrder = state.borrowCart.length > 0 || Boolean(state.activeLoan);
    if (!hasBorrowOrder) {
      return {
        ok: false,
        code: 'NEEDS_BORROW_ORDER',
        reason_bn: 'নতুন বই ডিসকাউন্টে ও বিনামূল্যে ডেলিভারিতে পেতে অন্তত 1টি ধারের বই কার্টে যোগ করুন অথবা সক্রিয় ধার থাকতে হবে।'
      };
    }

    return { ok: true, code: 'OK', reason_bn: '' };
  }

  function addToBorrowCart(bookId) {
    const check = canAddBorrowBook(bookId);
    if (!check.ok) return check;
    const next = deepClone(state);
    next.borrowCart.push({ bookId: Number(bookId), addedAt: Date.now() });
    saveState(next);
    return { ok: true, code: 'ADDED', reason_bn: 'বইটি আপনার ধারের তালিকায় যোগ হয়েছে।' };
  }

  function removeFromBorrowCart(bookId) {
    const next = deepClone(state);
    next.borrowCart = next.borrowCart.filter(function (i) {
      return i.bookId !== Number(bookId);
    });
    saveState(next);
    return { ok: true };
  }

  function addToBuyCart(bookId, qty) {
    const check = canAddBuyBook(bookId);
    if (!check.ok) return check;
    const addQty = Math.max(1, Number(qty) || 1);
    const next = deepClone(state);
    const existing = next.buyCart.find(function (i) {
      return i.bookId === Number(bookId);
    });
    if (existing) {
      existing.qty = Math.min(5, (existing.qty || 1) + addQty);
    } else {
      next.buyCart.push({ bookId: Number(bookId), qty: Math.min(5, addQty), addedAt: Date.now() });
    }
    saveState(next);
    return { ok: true, code: 'ADDED', reason_bn: 'নতুন কপি কার্টে যোগ হয়েছে (অতিরিক্ত ডেলিভারি চার্জ ৳0)।' };
  }

  function updateBuyQty(bookId, delta) {
    const next = deepClone(state);
    const idx = next.buyCart.findIndex(function (i) {
      return i.bookId === Number(bookId);
    });
    if (idx === -1) return { ok: false };
    const updated = (next.buyCart[idx].qty || 1) + Number(delta);
    if (updated <= 0) {
      next.buyCart.splice(idx, 1);
    } else {
      next.buyCart[idx].qty = Math.min(5, updated);
    }
    saveState(next);
    return { ok: true };
  }

  function removeFromBuyCart(bookId) {
    const next = deepClone(state);
    next.buyCart = next.buyCart.filter(function (i) {
      return i.bookId !== Number(bookId);
    });
    saveState(next);
    return { ok: true };
  }

  function clearCart() {
    const next = deepClone(state);
    next.borrowCart = [];
    next.buyCart = [];
    saveState(next);
  }

  /* ------------------------------------------------------------------------
     6. Saved Books, Membership, Checkout, Loan Actions, Addresses & Requests
     ------------------------------------------------------------------------ */
  function isBookSaved(bookId) {
    return state.savedBookIds.indexOf(Number(bookId)) !== -1;
  }

  function toggleSavedBook(bookId) {
    const id = Number(bookId);
    const next = deepClone(state);
    const idx = next.savedBookIds.indexOf(id);
    let saved = false;
    if (idx === -1) {
      next.savedBookIds.push(id);
      saved = true;
    } else {
      next.savedBookIds.splice(idx, 1);
      saved = false;
    }
    saveState(next);
    return saved;
  }

  function submitMembershipApplication(payload) {
    const rules = getData().BUSINESS_RULES;
    const next = deepClone(state);
    const estLimit = Math.min(
      Number(payload.amount_bdt || payload.estimated_value_bdt || 0),
      rules.MAX_BORROW_VALUE_BDT
    );

    next.currentPersona = 'pending';
    if (payload.name_bn) next.profile.name_bn = payload.name_bn;
    if (payload.phone) next.profile.phone = payload.phone;
    if (payload.district_bn) next.profile.district_bn = payload.district_bn;

    next.membership = {
      path: payload.path,
      path_bn: payload.path === 'donate' ? 'বই প্রদান' : 'লাইব্রেরি উন্নয়ন তহবিল',
      contribution_bdt: Number(payload.amount_bdt || payload.estimated_value_bdt || 0),
      borrow_limit_bdt: estLimit,
      max_books: rules.MAX_BORROW_BOOKS,
      validity_years: rules.MEMBERSHIP_YEARS,
      start_date_bn: 'যাচাইয়ের পর সক্রিয় হবে',
      end_date_bn: '—'
    };

    next.membershipApplication = Object.assign(
      {
        id: 'APP-2026-' + toBnDigits(Math.floor(100 + Math.random() * 899)),
        submitted_at_bn: '24 ডিসেম্বর 2026',
        status_bn: 'অ্যাডমিন যাচাইকরণ অপেক্ষমাণ'
      },
      payload
    );

    saveState(next);
    return next.membershipApplication;
  }

  function clearMembershipApplication() {
    const next = deepClone(state);
    next.membershipApplication = null;
    saveState(next);
    return next;
  }

  function simulateLogin(opts) {
    const options = opts || {};
    const target = normalizePersonaKey(options.targetPersona || 'pending');
    const next = buildInitialState(target);
    next.bookRequests = state.bookRequests || [];
    if (options.clearApplication) {
      next.membershipApplication = null;
    }
    if (options.name_bn) next.profile.name_bn = options.name_bn;
    if (options.email) next.profile.email = options.email;
    if (options.phone) next.profile.phone = options.phone;
    saveState(next);
    return next;
  }

  function placeOrder(orderPayload) {
    const rules = getData().BUSINESS_RULES;
    const borrowBooks = getBorrowCartBooks();
    const buyItems = getBuyCartItems();

    if (borrowBooks.length === 0 && !state.activeLoan) {
      return {
        ok: false,
        reason_bn: 'অর্ডার নিশ্চিত করতে অন্তত 1টি ধারের বই থাকতে হবে।'
      };
    }

    const courierFee =
      orderPayload.courier_zone === 'dhaka_outside'
        ? rules.COURIER_DHAKA_OUTSIDE_BDT
        : rules.COURIER_DHAKA_INSIDE_BDT;
    const serviceFee = borrowBooks.length > 0 ? rules.SERVICE_FEE_BDT : 0;
    const buySubtotal = buyItems.reduce(function (s, i) {
      return s + i.subtotal;
    }, 0);
    const totalPayable = serviceFee + (borrowBooks.length > 0 ? courierFee : 0) + buySubtotal;

    const orderId = 'SPH-2026-' + toBnDigits(Math.floor(1000 + Math.random() * 8999));
    const next = deepClone(state);

    if (borrowBooks.length > 0) {
      next.activeLoan = {
        order_id: orderId,
        ordered_date_bn: '24 ডিসেম্বর 2026',
        due_date_bn: '23 জানুয়ারী 2027',
        days_left: rules.LOAN_DAYS,
        step_index: 1,
        status_bn: 'অর্ডার গৃহীত হয়েছে',
        courier_bn: 'কুরিয়ার বুকিং প্রক্রিয়াধীন',
        courier_zone: orderPayload.courier_zone || 'dhaka_inside',
        service_fee_bdt: serviceFee,
        courier_fee_bdt: courierFee,
        payment_method_bn: orderPayload.payment_method_bn || 'ক্যাশ অন ডেলিভারি',
        return_requested: false,
        return_pickup_info: null,
        renewal_requested: false,
        books: borrowBooks.map(function (b) {
          return {
            book_id: b.id,
            title_bn: b.title_bn,
            author_bn: b.author_bn,
            mrp: b.mrp,
            sale_price: b.sale_price,
            can_buy_new: b.can_buy_new,
            cover_palette: b.cover_palette
          };
        })
      };
    }

    if (buyItems.length > 0) {
      buyItems.forEach(function (item) {
        next.purchasedHistory.unshift({
          order_id: orderId,
          book_id: item.book.id,
          title_bn: item.book.title_bn + (item.qty > 1 ? ' × ' + toBnDigits(item.qty) : ' (নতুন কপি)'),
          author_bn: item.book.author_bn,
          date_bn: '24 ডিসেম্বর 2026',
          paid_bdt: item.subtotal,
          delivery_bdt: 0
        });
      });
    }

    next.borrowCart = [];
    next.buyCart = [];
    saveState(next);

    return {
      ok: true,
      order_id: orderId,
      service_fee_bdt: serviceFee,
      courier_fee_bdt: borrowBooks.length > 0 ? courierFee : 0,
      buy_subtotal_bdt: buySubtotal,
      total_payable_bdt: totalPayable
    };
  }

  function requestReturnPickup(pickupPayload) {
    if (!state.activeLoan) return { ok: false };
    const next = deepClone(state);
    next.activeLoan.return_requested = true;
    next.activeLoan.step_index = 4;
    next.activeLoan.status_bn = 'ফেরত পিকআপ অনুরোধ গৃহীত (কুরিয়ার নির্ধারণ অপেক্ষমাণ)';
    next.activeLoan.return_pickup_info = pickupPayload || {};
    saveState(next);
    return { ok: true, activeLoan: next.activeLoan };
  }

  function requestLoanRenewal(renewalPayload) {
    if (!state.activeLoan) return { ok: false };
    const next = deepClone(state);
    next.activeLoan.renewal_requested = true;
    next.activeLoan.renewal_note = (renewalPayload && renewalPayload.note) || '';
    saveState(next);
    return { ok: true, activeLoan: next.activeLoan };
  }

  function addAddress(addr) {
    const next = deepClone(state);
    if (next.addresses.length >= 3) {
      return { ok: false, reason_bn: 'সর্বোচ্চ 3টি ঠিকানা সংরক্ষণ করা যাবে।' };
    }
    const newAddr = Object.assign(
      {
        id: 'addr-' + Date.now(),
        is_default: next.addresses.length === 0
      },
      addr
    );
    if (newAddr.is_default) {
      next.addresses.forEach(function (a) {
        a.is_default = false;
      });
    }
    next.addresses.push(newAddr);
    saveState(next);
    return { ok: true, address: newAddr };
  }

  function removeAddress(addrId) {
    const next = deepClone(state);
    next.addresses = next.addresses.filter(function (a) {
      return a.id !== addrId;
    });
    if (next.addresses.length > 0 && !next.addresses.some(function (a) { return a.is_default; })) {
      next.addresses[0].is_default = true;
    }
    saveState(next);
    return { ok: true };
  }

  function setDefaultAddress(addrId) {
    const next = deepClone(state);
    next.addresses.forEach(function (a) {
      a.is_default = a.id === addrId;
    });
    saveState(next);
    return { ok: true };
  }

  function updateProfile(patch) {
    const next = deepClone(state);
    next.profile = Object.assign({}, next.profile, patch);
    saveState(next);
    return { ok: true, profile: next.profile };
  }

  function addBookRequest(reqPayload) {
    const next = deepClone(state);
    const entry = {
      id: 'REQ-' + toBnDigits(next.bookRequests.length + 1),
      title_bn: reqPayload.title_bn,
      author_bn: reqPayload.author_bn,
      publisher_bn: reqPayload.publisher_bn || '',
      note_bn: reqPayload.note_bn || '',
      created_at_bn: '24 ডিসেম্বর 2026',
      status_bn: 'অনুরোধ গৃহীত'
    };
    next.bookRequests.unshift(entry);
    saveState(next);
    return { ok: true, request: entry };
  }

  /* ------------------------------------------------------------------------
     Expose Public API
     ------------------------------------------------------------------------ */
  const SphotikStore = {
    // Formatters
    toBnDigits: toBnDigits,
    toEnDigits: toEnDigits,
    formatNumberBn: formatNumberBn,
    formatBDT: formatBDT,
    // Search
    searchBooks: searchBooks,
    // State & Personas
    getState: getState,
    subscribe: subscribe,
    setPersona: setPersona,
    resetDemoData: resetDemoData,
    getCurrentUser: getCurrentUser,
    isGuest: isGuest,
    isPending: isPending,
    isActiveMember: isActiveMember,
    getBookById: getBookById,
    // Cart & Strict Limit Validators
    getBorrowCartBooks: getBorrowCartBooks,
    getBuyCartItems: getBuyCartItems,
    getBorrowCartMetrics: getBorrowCartMetrics,
    getCartTotalCount: getCartTotalCount,
    canAddBorrowBook: canAddBorrowBook,
    canAddBuyBook: canAddBuyBook,
    addToBorrowCart: addToBorrowCart,
    removeFromBorrowCart: removeFromBorrowCart,
    addToBuyCart: addToBuyCart,
    updateBuyQty: updateBuyQty,
    removeFromBuyCart: removeFromBuyCart,
    clearCart: clearCart,
    // Saved / Membership / Orders / Loans / Profile / Requests
    isBookSaved: isBookSaved,
    toggleSavedBook: toggleSavedBook,
    submitMembershipApplication: submitMembershipApplication,
    clearMembershipApplication: clearMembershipApplication,
    simulateLogin: simulateLogin,
    placeOrder: placeOrder,
    requestReturnPickup: requestReturnPickup,
    requestLoanRenewal: requestLoanRenewal,
    addAddress: addAddress,
    removeAddress: removeAddress,
    setDefaultAddress: setDefaultAddress,
    updateProfile: updateProfile,
    addBookRequest: addBookRequest
  };

  global.SphotikStore = SphotikStore;

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = SphotikStore;
  }
})(typeof window !== 'undefined' ? window : globalThis);
