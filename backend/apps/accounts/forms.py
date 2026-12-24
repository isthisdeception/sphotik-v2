"""100% Bangla Login & Registration Forms for SPHOTIK."""

from django import forms
from django.contrib.auth import authenticate, get_user_model
from django.core.exceptions import ValidationError
from django.core.validators import validate_email

from apps.accounts.models import is_valid_bd_phone, normalize_bd_phone
from apps.core.images import process_avatar_image

User = get_user_model()


class BanglaLoginForm(forms.Form):
    identifier = forms.CharField(
        label='ইমেইল অথবা মোবাইল নম্বর',
        max_length=150,
        error_messages={'required': 'অনুগ্রহ করে ইমেইল অথবা মোবাইল নম্বর লিখুন।'},
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'যেমন: ০১৭১২-XXXXXX বা name@email.com',
            'autocomplete': 'username',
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
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        identifier = (cleaned.get('identifier') or '').strip()
        password = cleaned.get('password') or ''

        if identifier and password:
            user = authenticate(self.request, username=identifier, password=password)
            if user is None:
                raise ValidationError('ইমেইল/মোবাইল নম্বর অথবা পাসওয়ার্ড সঠিক নয়।')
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
    identifier = forms.CharField(
        label='ইমেইল অথবা মোবাইল নম্বর',
        max_length=150,
        error_messages={'required': 'ইমেইল অথবা মোবাইল নম্বর আবশ্যক।'},
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'যেমন: ০১৭১২-XXXXXX বা name@email.com',
        }),
    )
    password = forms.CharField(
        label='পাসওয়ার্ড',
        min_length=6,
        error_messages={
            'required': 'অনুগ্রহ করে পাসওয়ার্ড লিখুন।',
            'min_length': 'পাসওয়ার্ড কমপক্ষে ৬ অক্ষরের হতে হবে।',
        },
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'কমপক্ষে ৬ অক্ষরের পাসওয়ার্ড',
            'autocomplete': 'new-password',
        }),
    )
    profile_image = forms.ImageField(
        label='প্রোফাইল ছবি (ঐচ্ছিক)',
        required=False,
        widget=forms.ClearableFileInput(attrs={
            'class': 'form-control form-control-sm',
            'accept': 'image/jpeg,image/png,image/webp',
        }),
    )

    def clean_identifier(self):
        raw = (self.cleaned_data.get('identifier') or '').strip()
        if '@' in raw:
            email = raw.lower()
            try:
                validate_email(email)
            except ValidationError as exc:
                raise ValidationError('অনুগ্রহ করে একটি সঠিক ইমেইল ঠিকানা লিখুন।') from exc
            if User.objects.filter(email__iexact=email).exists():
                raise ValidationError('এই ইমেইল দিয়ে ইতিমধ্যেই একটি অ্যাকাউন্ট রয়েছে।')
            self._parsed_email = email
            self._parsed_phone = None
            return email

        if is_valid_bd_phone(raw):
            phone = normalize_bd_phone(raw)
            if User.objects.filter(phone=phone).exists():
                raise ValidationError('এই মোবাইল নম্বর দিয়ে ইতিমধ্যেই একটি অ্যাকাউন্ট রয়েছে।')
            self._parsed_email = None
            self._parsed_phone = phone
            return phone

        raise ValidationError('সঠিক ইমেইল অথবা ১১ অঙ্কের বাংলাদেশি মোবাইল নম্বর লিখুন (যেমন: ০১৭XXXXXXXX)।')

    def clean_profile_image(self):
        uploaded = self.cleaned_data.get('profile_image')
        if not uploaded:
            return None
        return process_avatar_image(uploaded)

    def save(self):
        full_name = self.cleaned_data['full_name_bn'].strip()
        password = self.cleaned_data['password']
        avatar_file = self.cleaned_data.get('profile_image')

        user = User.objects.create_user(
            email=getattr(self, '_parsed_email', None),
            phone=getattr(self, '_parsed_phone', None),
            password=password,
            full_name_bn=full_name,
        )
        if avatar_file:
            user.profile_image.save(avatar_file.name, avatar_file, save=True)
        return user
