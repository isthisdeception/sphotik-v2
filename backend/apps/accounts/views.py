"""Authentication views for SPHOTIK (/login/, /signup/, /logout/, /auth/google/)."""

from django.contrib import messages
from django.contrib.auth import login, logout
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from apps.accounts.forms import BanglaLoginForm, BanglaSignupForm


def _get_safe_next_url(request, default='/') -> str:
    candidate = request.POST.get('next') or request.GET.get('next') or ''
    if candidate and url_has_allowed_host_and_scheme(
        url=candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return candidate
    return default


def login_view(request):
    next_url = _get_safe_next_url(request, default='/')
    active_tab = 'signup' if request.GET.get('tab') == 'signup' else 'login'

    login_form = BanglaLoginForm(request=request)
    signup_form = BanglaSignupForm()

    if request.method == 'POST' and not request.user.is_authenticated:
        login_form = BanglaLoginForm(request=request, data=request.POST)
        if login_form.is_valid():
            login(request, login_form.get_user())
            messages.success(request, 'সফলভাবে লগইন সম্পন্ন হয়েছে।')
            return redirect(next_url)
        active_tab = 'login'

    return render(request, 'accounts/login.html', {
        'login_form': login_form,
        'signup_form': signup_form,
        'active_tab': active_tab,
        'next_url': next_url,
    })


def signup_view(request):
    next_url = _get_safe_next_url(request, default='/')
    login_form = BanglaLoginForm(request=request)
    signup_form = BanglaSignupForm()

    if request.method == 'POST' and not request.user.is_authenticated:
        signup_form = BanglaSignupForm(data=request.POST, files=request.FILES)
        if signup_form.is_valid():
            user = signup_form.save()
            login(request, user, backend='apps.accounts.backends.EmailOrPhoneBackend')
            messages.success(request, 'আপনার নতুন অ্যাকাউন্ট তৈরি হয়েছে। স্ফটিকে স্বাগতম!')
            return redirect(next_url)

    return render(request, 'accounts/login.html', {
        'login_form': login_form,
        'signup_form': signup_form,
        'active_tab': 'signup',
        'next_url': next_url,
    })


@require_POST
def logout_view(request):
    if request.user.is_authenticated:
        logout(request)
        messages.info(request, 'সফলভাবে লগআউট সম্পন্ন হয়েছে।')
    return redirect('library:home')


def google_auth_placeholder_view(request):
    """django-allauth ready hook for Google OAuth without breaking local development."""
    messages.info(
        request,
        'Google লগইন প্রোডাকশন সেটআপে যুক্ত করা হবে। আপাতত ইমেইল অথবা মোবাইল নম্বর দিয়ে লগইন করুন।',
    )
    next_url = request.GET.get('next', '')
    if next_url:
        return redirect(f'/login/?next={next_url}')
    return redirect('accounts:login')
