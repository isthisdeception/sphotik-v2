"""Custom authentication backend allowing login via email, Bangladeshi phone, or username."""

from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.db.models import Q

from apps.accounts.models import normalize_bd_phone

User = get_user_model()


class EmailOrPhoneBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        identifier = (username or kwargs.get('email') or kwargs.get('phone') or '').strip()
        if not identifier or not password:
            return None

        norm_email = identifier.lower()
        norm_phone = normalize_bd_phone(identifier)

        query = Q(username__iexact=identifier) | Q(email__iexact=norm_email)
        if norm_phone:
            query |= Q(phone=norm_phone)

        try:
            user = User.objects.get(query)
        except (User.DoesNotExist, User.MultipleObjectsReturned):
            return None

        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
