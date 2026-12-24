/* ==========================================================================
   SPHOTIK (স্ফটিক) — Login & Registration Controller (login.html)
   Handles Login/Signup tabs, Google simulated sign-in, ?next=... redirect,
   and persona promotion so guest users can immediately complete membership.
   ========================================================================== */

(function () {
  'use strict';

  function getSafeNextUrl() {
    const params = new URLSearchParams(window.location.search);
    const next = params.get('next');
    if (!next) return 'profile.html';
    // Only allow relative local pages (prevent open redirects)
    if (/^[a-zA-Z0-9._-]+\.html(\?.*)?$/.test(next)) {
      return next;
    }
    return 'profile.html';
  }

  function isMembershipRedirect(nextUrl) {
    return nextUrl.indexOf('membership.html') === 0;
  }

  function initLoginPage() {
    const store = window.SphotikStore;
    const layout = window.SphotikLayout;
    if (!store || !layout) return;

    const nextUrl = getSafeNextUrl();
    const noteEl = document.getElementById('authContextNote');
    if (noteEl && isMembershipRedirect(nextUrl)) {
      noteEl.textContent = 'সদস্যপদের আবেদন পূরণ করার আগে আপনার অ্যাকাউন্টে লগইন করুন।';
    }

    renderAuthVisibility(store, layout);
    bindTabs();
    bindForms(store, layout, nextUrl);

    document.addEventListener('sphotik:persona-change', function () {
      renderAuthVisibility(store, layout);
    });
  }

  function renderAuthVisibility(store, layout) {
    const loggedInBox = document.getElementById('alreadyLoggedInBox');
    const authCard = document.getElementById('authCardWrap');
    const userLine = document.getElementById('alreadyLoggedInUser');
    const logoutBtn = document.getElementById('logoutBtn');
    if (!loggedInBox || !authCard) return;

    const user = store.getCurrentUser();
    if (user.logged_in) {
      loggedInBox.classList.remove('d-none');
      authCard.classList.add('d-none');
      if (userLine) {
        const statusLabel = user.persona === 'active' ? 'সক্রিয় সদস্য' : 'অপেক্ষমাণ সদস্য';
        userLine.textContent = (user.name_bn || 'পাঠক') + ' · ' + statusLabel;
      }
      if (logoutBtn && !logoutBtn.dataset.bound) {
        logoutBtn.dataset.bound = '1';
        logoutBtn.addEventListener('click', function () {
          store.setPersona('guest');
          layout.showToast('সফলভাবে লগআউট সম্পন্ন হয়েছে।', 'info');
          renderAuthVisibility(store, layout);
        });
      }
    } else {
      loggedInBox.classList.add('d-none');
      authCard.classList.remove('d-none');
    }
  }

  function bindTabs() {
    const tabBtns = document.querySelectorAll('[data-auth-tab]');
    const loginForm = document.getElementById('loginForm');
    const signupForm = document.getElementById('signupForm');

    tabBtns.forEach(function (btn) {
      btn.addEventListener('click', function () {
        const mode = btn.getAttribute('data-auth-tab');
        tabBtns.forEach(function (b) {
          const active = b === btn;
          b.classList.toggle('is-active', active);
          b.setAttribute('aria-selected', active ? 'true' : 'false');
        });
        if (loginForm) loginForm.classList.toggle('d-none', mode !== 'login');
        if (signupForm) signupForm.classList.toggle('d-none', mode !== 'signup');
      });
    });
  }

  function completeSimulatedAuth(store, layout, nextUrl, profilePatch, isSignup) {
    const goingToMembership = isMembershipRedirect(nextUrl);
    // If heading to membership form or registering fresh, enter logged-in applicant state
    const targetPersona = (goingToMembership || isSignup) ? 'pending' : 'active';
    store.simulateLogin({
      targetPersona: targetPersona,
      clearApplication: goingToMembership || isSignup,
      name_bn: profilePatch.name_bn,
      email: profilePatch.email,
      phone: profilePatch.phone
    });

    layout.showToast(
      isSignup ? 'অ্যাকাউন্ট তৈরি হয়েছে। স্বাগতম!' : 'সফলভাবে লগইন সম্পন্ন হয়েছে।',
      'success'
    );

    setTimeout(function () {
      window.location.href = nextUrl;
    }, 350);
  }

  function bindForms(store, layout, nextUrl) {
    const googleBtn = document.getElementById('googleAuthBtn');
    const loginForm = document.getElementById('loginForm');
    const signupForm = document.getElementById('signupForm');

    if (googleBtn) {
      googleBtn.addEventListener('click', function () {
        completeSimulatedAuth(store, layout, nextUrl, {
          name_bn: 'নাবিল আহমেদ',
          email: 'nabil.ahmed@gmail.com',
          phone: '০১৭১৫-৮৮৯০১২'
        }, isMembershipRedirect(nextUrl));
      });
    }

    if (loginForm) {
      loginForm.addEventListener('submit', function (e) {
        e.preventDefault();
        const idVal = (document.getElementById('loginIdentifier').value || '').trim();
        const passVal = (document.getElementById('loginPassword').value || '').trim();
        const errEl = document.getElementById('loginError');

        if (!idVal || !passVal) {
          if (errEl) {
            errEl.textContent = 'অনুগ্রহ করে ইমেইল/মোবাইল নম্বর এবং পাসওয়ার্ড উভয়ই লিখুন।';
            errEl.classList.remove('d-none');
          }
          return;
        }

        if (errEl) errEl.classList.add('d-none');
        const isEmail = idVal.indexOf('@') !== -1;
        completeSimulatedAuth(store, layout, nextUrl, {
          email: isEmail ? idVal : '',
          phone: isEmail ? '' : idVal
        }, false);
      });
    }

    if (signupForm) {
      signupForm.addEventListener('submit', function (e) {
        e.preventDefault();
        const nameVal = (document.getElementById('signupName').value || '').trim();
        const idVal = (document.getElementById('signupIdentifier').value || '').trim();
        const passVal = (document.getElementById('signupPassword').value || '').trim();
        const errEl = document.getElementById('signupError');

        if (!nameVal || !idVal || passVal.length < 6) {
          if (errEl) {
            errEl.textContent = 'পূর্ণ নাম, ইমেইল/মোবাইল এবং কমপক্ষে ৬ অক্ষরের পাসওয়ার্ড দিন।';
            errEl.classList.remove('d-none');
          }
          return;
        }

        if (errEl) errEl.classList.add('d-none');
        const isEmail = idVal.indexOf('@') !== -1;
        completeSimulatedAuth(store, layout, nextUrl, {
          name_bn: nameVal,
          email: isEmail ? idVal : '',
          phone: isEmail ? '' : idVal
        }, true);
      });
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initLoginPage);
  } else {
    initLoginPage();
  }
})();
