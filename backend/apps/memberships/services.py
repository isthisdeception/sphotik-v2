"""
SPHOTIK (স্ফটিক) — Atomic Membership Approval & Donor Sync Service
Approving a membership application:
1) Links matching user by phone if guest application, then activates user membership
   for 3 years with borrow_limit_bdt = min(value, 3000).
2) For Book Contribution ('donate'), creates/updates the public Donor record
   and copies any ApplicationBookItem records into DonatedBook.
"""

from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User, normalize_bd_phone
from apps.donations.models import DonatedBook, Donor
from apps.library.models import Book
from apps.memberships.models import MembershipApplication

_FALLBACK_PALETTES = (
    'cover-forest', 'cover-terracotta', 'cover-indigo',
    'cover-ochre', 'cover-slate', 'cover-plum', 'cover-parchment',
)


@transaction.atomic
def approve_application(application: MembershipApplication, reviewer=None, admin_note: str = '') -> MembershipApplication:
    """Atomically approve a pending application, activate 3-year membership (when user linked), and sync Donor."""
    app = MembershipApplication.objects.select_for_update().select_related('user').get(pk=application.pk)
    if app.status == MembershipApplication.Status.APPROVED:
        return app

    now = timezone.now()
    years = settings.SPHOTIK_RULES.get('MEMBERSHIP_YEARS', 3)
    cap = settings.SPHOTIK_RULES.get('MAX_BORROW_VALUE_BDT', 3000)

    # Auto-link an existing user account by normalized phone if guest submitted without login
    user = app.user
    if user is None and app.phone:
        norm_phone = normalize_bd_phone(app.phone)
        if norm_phone:
            user = User.objects.filter(phone=norm_phone).first()
            if user is not None:
                app.user = user

    verified_value = app.estimated_value_bdt if app.path == MembershipApplication.Path.DONATE else app.fund_amount_bdt
    borrow_limit = min(int(verified_value or 0), cap)

    app.status = MembershipApplication.Status.APPROVED
    app.reviewed_by = reviewer
    app.reviewed_at = now
    if admin_note:
        app.admin_note = admin_note
    app.save(update_fields=['user', 'status', 'reviewed_by', 'reviewed_at', 'admin_note'])

    if user is not None:
        user.membership_status = User.MembershipStatus.ACTIVE
        user.membership_path = (
            User.MembershipPath.DONATE
            if app.path == MembershipApplication.Path.DONATE
            else User.MembershipPath.FUND
        )
        user.borrow_limit_bdt = borrow_limit
        user.membership_started_at = now
        user.membership_expires_at = now + timedelta(days=365 * years)
        if app.full_name_bn and not user.full_name_bn:
            user.full_name_bn = app.full_name_bn
        if app.district_bn:
            user.district_bn = app.district_bn
        user.save()

    # Auto-create/update public Donor record & donated books for Book Contribution path
    if app.path == MembershipApplication.Path.DONATE:
        donor_name = app.full_name_bn or (user.full_name_bn if user else '') or app.phone or 'সদস্য'
        donor_district = app.district_bn or (user.district_bn if user else '') or 'ঢাকা'

        if user is not None:
            donor, _ = Donor.objects.get_or_create(
                user=user,
                defaults={
                    'display_name_bn': donor_name,
                    'district_bn': donor_district,
                    'joined_date': timezone.localdate(),
                    'is_public': True,
                },
            )
            updated = False
            if not donor.display_name_bn:
                donor.display_name_bn = donor_name
                updated = True
            if donor_district and donor.district_bn != donor_district:
                donor.district_bn = donor_district
                updated = True
            if updated:
                donor.save()
        else:
            donor, _ = Donor.objects.get_or_create(
                user=None,
                display_name_bn=donor_name,
                defaults={
                    'district_bn': donor_district,
                    'joined_date': timezone.localdate(),
                    'is_public': True,
                },
            )

        title_to_book = {b.title_bn: b for b in Book.objects.all()}
        for idx, item in enumerate(app.book_items.all()):
            DonatedBook.objects.create(
                donor=donor,
                title_bn=item.title_bn,
                author_bn=item.author_bn,
                mrp=item.mrp,
                condition_bn=item.condition_bn,
                donated_date=timezone.localdate(),
                cover_palette=_FALLBACK_PALETTES[idx % len(_FALLBACK_PALETTES)],
                cover_image=item.photo if item.photo else None,
                linked_book=title_to_book.get(item.title_bn),
            )

    return app


@transaction.atomic
def reject_application(application: MembershipApplication, reviewer=None, admin_note: str = '') -> MembershipApplication:
    """Reject a pending membership application and reset user status if not active."""
    app = MembershipApplication.objects.select_for_update().select_related('user').get(pk=application.pk)
    app.status = MembershipApplication.Status.REJECTED
    app.reviewed_by = reviewer
    app.reviewed_at = timezone.now()
    if admin_note:
        app.admin_note = admin_note
    app.save(update_fields=['status', 'reviewed_by', 'reviewed_at', 'admin_note'])

    user = app.user
    if user is not None and user.membership_status == User.MembershipStatus.PENDING:
        user.membership_status = User.MembershipStatus.NONE
        user.save(update_fields=['membership_status'])

    return app
