"""100% Bangla Email-Only Login & Manual Registration Forms (with Email Verification) for SPHOTIK."""

from django import forms
from django.contrib.auth import authenticate, get_user_model
from django.core.exceptions import ValidationError
from django.core.validators import validate_email

from apps.core.images import process_avatar_image

User = get_user_model()


class BanglaLoginForm(forms.Form):
    email = forms.EmailField(
        label='ইমেইল ঠিকানা',
        max_length=150,
        error_messages={
            'required': 'অনুগ্রহ করে আপনার ইমেইল ঠিকানা লিখুন।',
            'invalid': 'অনুগ্রহ করে একটি সঠিক ইমেইল ঠিকানা লিখুন।',
        },
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'name@email.com',
            'autocomplete': 'email',
        }),
    )
    password = forms.CharField(
        label='পাসওয়ার্ড',
        error_messages={'required': 'অনুগ্রহ করে পাসওয়ার্ড লিখুন।'},
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'আপনার পাসওয়ার্ড লিখুন',
            'autocomplete': 'current-password',
        }),
    )

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user_cache = None
        self.unverified_user = None
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        email = (cleaned.get('email') or '').strip().lower()
        password = cleaned.get('password') or ''

        if email and password:
            user = authenticate(self.request, username=email, password=password)
            if user is None:
                raise ValidationError('ইমেইল অথবা পাসওয়ার্ড সঠিক নয়।')
            if user.email and not user.email_verified and not user.is_staff:
                self.unverified_user = user
                raise ValidationError(
                    'লগইন করার আগে আপনার ইমেইল ভেরিফাই করুন। ইনবক্সে পাঠানো লিংকে ক্লিক করুন অথবা নিচ থেকে নতুন লিংক পাঠান।'
                )
            self.user_cache = user
        return cleaned

    def get_user(self):
        return self.user_cache


class BanglaSignupForm(forms.Form):
    full_name_bn = forms.CharField(
        label='পূর্ণ নাম',
        max_length=150,
        error_messages={'required': 'অনুগ্রহ করে আপনার পূর্ণ নাম লিখুন।'},
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'আপনার পূর্ণ নাম লিখুন',
            'autocomplete': 'name',
        }),
    )
    email = forms.EmailField(
        label='ইমেইল ঠিকানা',
        max_length=150,
        error_messages={
            'required': 'ইমেইল ঠিকানা আবশ্যক (ভেরিফিকেশনের জন্য)।',
            'invalid': 'অনুগ্রহ করে একটি সঠিক ইমেইল ঠিকানা লিখুন।',
        },
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'name@email.com',
            'autocomplete': 'email',
        }),
    )
    password = forms.CharField(
        label='পাসওয়ার্ড',
        min_length=6,
        error_messages={
            'required': 'অনুগ্রহ করে পাসওয়ার্ড লিখুন।',
            'min_length': 'পাসওয়ার্ড কমপক্ষে 6 অক্ষরের হতে হবে।',
        },
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'কমপক্ষে 6 অক্ষরের পাসওয়ার্ড',
            'autocomplete': 'new-password',
        }),
    )
    profile_image = forms.ImageField(
        label='প্রোফাইল ছবি (ঐচ্ছিক)',
        required=False,
        widget=forms.ClearableFileInput(attrs={
            'class': 'form-control form-control-sm',
            'accept': 'image/*,.heic,.heif,.avif,.webp',
        }),
    )

    def clean_email(self):
        email = (self.cleaned_data.get('email') or '').strip().lower()
        try:
            validate_email(email)
        except ValidationError as exc:
            raise ValidationError('অনুগ্রহ করে একটি সঠিক ইমেইল ঠিকানা লিখুন।') from exc
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError('এই ইমেইল দিয়ে ইতিমধ্যেই একটি অ্যাকাউন্ট রয়েছে।')
        return email

    def clean_profile_image(self):
        uploaded = self.cleaned_data.get('profile_image')
        if not uploaded:
            return None
        return process_avatar_image(uploaded)

    def save(self):
        full_name = self.cleaned_data['full_name_bn'].strip()
        email = self.cleaned_data['email']
        password = self.cleaned_data['password']
        avatar_file = self.cleaned_data.get('profile_image')

        user = User.objects.create_user(
            email=email,
            phone=None,
            password=password,
            full_name_bn=full_name,
            email_verified=False,
            auth_provider=User.AuthProvider.MANUAL,
        )
        if avatar_file:
            user.profile_image.save(avatar_file.name, avatar_file, save=True)
        return user
