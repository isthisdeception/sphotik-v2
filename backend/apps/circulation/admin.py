from datetime import timedelta

from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Exists, OuterRef, Q
from django.http import HttpResponseRedirect
from django.utils import timezone
from django.utils.html import format_html, format_html_join

from apps.circulation.models import (
    LoanOrder,
    LoanOrderBook,
    LoanRenewalRequest,
    PurchasedBookItem,
    ReturnPickupRequest,
)
from apps.circulation.services import (
    AUTO_READING_DELAY_DAYS,
    approve_pending_renewals_for_order,
    approve_renewal_request,
    assign_return_courier,
    complete_order_and_restore_stock,
    extend_order_due_date,
    mark_order_delivered,
    mark_order_dispatched,
    sync_auto_reading_orders,
)
from apps.core.admin_mixins import (
    BilingualChoicesAdminMixin,
    make_bilingual_filter,
)

STAGE_META = {
    LoanOrder.Status.RECEIVED: ('1/5 · Order Confirmed', '#475569', '#F1F5F9'),
    LoanOrder.Status.DISPATCHED: ('2/5 · Dispatched', '#1D4ED8', '#DBEAFE'),
    LoanOrder.Status.DELIVERED: ('3/5 · Reading Active', '#15803D', '#DCFCE7'),
    LoanOrder.Status.RETURN_REQUESTED: ('4/5 · Return Requested', '#B45309', '#FEF3C7'),
    LoanOrder.Status.RETURN_COURIER_ASSIGNED: ('4/5 · Return Courier Set', '#6D28D9', '#EDE9FE'),
    LoanOrder.Status.COMPLETED: ('5/5 · Returned to Library', '#0F766E', '#CCFBF1'),
}

PURCHASE_ONLY_STAGE_META = {
    LoanOrder.Status.RECEIVED: ('1/3 · Confirmed', '#475569', '#F1F5F9'),
    LoanOrder.Status.DISPATCHED: ('2/3 · Dispatched', '#1D4ED8', '#DBEAFE'),
    LoanOrder.Status.DELIVERED: ('3/3 · Delivered ✓', '#15803D', '#DCFCE7'),
    LoanOrder.Status.COMPLETED: ('3/3 · Delivered ✓', '#0F766E', '#CCFBF1'),
}


class JourneyStageFilter(admin.SimpleListFilter):
    title = 'Journey stage'
    parameter_name = 'stage'

    def lookups(self, request, model_admin):
        return [
            (LoanOrder.Status.RECEIVED, '1 · Order Confirmed'),
            (LoanOrder.Status.DISPATCHED, '2 · Dispatched (Auto-reading after 5d)'),
            (LoanOrder.Status.DELIVERED, '3 · Reading Active (30d)'),
            (LoanOrder.Status.RETURN_REQUESTED, '4 · Return Requested (Needs Courier ID)'),
            (LoanOrder.Status.RETURN_COURIER_ASSIGNED, '4 · Return Courier ID Set'),
            (LoanOrder.Status.COMPLETED, '5 · Returned to Library'),
        ]

    def queryset(self, request, queryset):
        if self.value():
            return queryset.filter(status=self.value())
        return queryset


class OrderTimeFilter(admin.SimpleListFilter):
    title = 'Order time'
    parameter_name = 'time_range'

    def lookups(self, request, model_admin):
        return [
            ('today', 'Today'),
            ('yesterday', 'Yesterday'),
            ('last_7_days', 'Last 7 days'),
            ('last_30_days', 'Last 30 days'),
            ('this_month', 'This month'),
            ('last_month', 'Last month'),
        ]

    def queryset(self, request, queryset):
        val = self.value()
        if not val:
            return queryset
        today = timezone.localdate()
        if val == 'today':
            return queryset.filter(ordered_at__date=today)
        if val == 'yesterday':
            return queryset.filter(ordered_at__date=today - timedelta(days=1))
        if val == 'last_7_days':
            return queryset.filter(ordered_at__date__gte=today - timedelta(days=7))
        if val == 'last_30_days':
            return queryset.filter(ordered_at__date__gte=today - timedelta(days=30))
        if val == 'this_month':
            return queryset.filter(ordered_at__year=today.year, ordered_at__month=today.month)
        if val == 'last_month':
            first_of_this_month = today.replace(day=1)
            last_month_end = first_of_this_month - timedelta(days=1)
            return queryset.filter(
                ordered_at__year=last_month_end.year,
                ordered_at__month=last_month_end.month,
            )
        return queryset


class DueDateFilter(admin.SimpleListFilter):
    title = 'Due date & call queue'
    parameter_name = 'due_status'

    def lookups(self, request, model_admin):
        return [
            ('overdue', 'Overdue (মেয়াদ উত্তীর্ণ)'),
            ('due_today', 'Due Today (আজ শেষ দিন)'),
            ('due_3d', 'Due Within 3 Days'),
            ('due_7d', 'Due Within 7 Days'),
            ('needs_call', 'Needs Call (Due ≤ 3d · No Return/Renewal)'),
            ('not_started', 'Reading Not Started Yet'),
        ]

    def queryset(self, request, queryset):
        val = self.value()
        if not val:
            return queryset
        today = timezone.localdate()
        active_loans = queryset.filter(borrowed_books__isnull=False).exclude(
            status=LoanOrder.Status.COMPLETED
        ).distinct()

        if val == 'overdue':
            return active_loans.filter(due_date__lt=today)
        if val == 'due_today':
            return active_loans.filter(due_date=today)
        if val == 'due_3d':
            return active_loans.filter(due_date__gte=today, due_date__lte=today + timedelta(days=3))
        if val == 'due_7d':
            return active_loans.filter(due_date__gte=today, due_date__lte=today + timedelta(days=7))
        if val == 'needs_call':
            pending_ren = LoanRenewalRequest.objects.filter(
                order_id=OuterRef('pk'),
                status=LoanRenewalRequest.Status.PENDING,
            )
            return active_loans.filter(
                status=LoanOrder.Status.DELIVERED,
                due_date__lte=today + timedelta(days=3),
            ).exclude(Exists(pending_ren))
        if val == 'not_started':
            return active_loans.filter(
                status__in=(LoanOrder.Status.RECEIVED, LoanOrder.Status.DISPATCHED)
            )
        return queryset


class RenewalStatusFilter(admin.SimpleListFilter):
    title = 'Extra time / renewal'
    parameter_name = 'renewal'

    def lookups(self, request, model_admin):
        return [
            ('pending', 'Pending Renewal Request (সময় বাড়াতে চায়)'),
            ('approved', 'Approved Renewal (সময় বাড়ানো হয়েছে)'),
            ('none', 'No Renewal Request'),
        ]

    def queryset(self, request, queryset):
        val = self.value()
        if not val:
            return queryset
        if val == 'pending':
            qs = LoanRenewalRequest.objects.filter(
                order_id=OuterRef('pk'),
                status=LoanRenewalRequest.Status.PENDING,
            )
            return queryset.filter(Exists(qs))
        if val == 'approved':
            qs = LoanRenewalRequest.objects.filter(
                order_id=OuterRef('pk'),
                status=LoanRenewalRequest.Status.APPROVED,
            )
            return queryset.filter(Exists(qs))
        if val == 'none':
            qs = LoanRenewalRequest.objects.filter(order_id=OuterRef('pk'))
            return queryset.filter(borrowed_books__isnull=False).exclude(Exists(qs)).distinct()
        return queryset


class ReturnCourierFilter(admin.SimpleListFilter):
    title = 'Return & courier ID'
    parameter_name = 'attention'

    def lookups(self, request, model_admin):
        return [
            ('needs_return_courier', 'Return Requested — Needs Courier ID'),
            ('returning', 'Return Courier ID Set (Coming Back)'),
            ('active', 'All Active Loans (Not Returned)'),
            ('completed', 'Returned to Library (Completed)'),
        ]

    def queryset(self, request, queryset):
        val = self.value()
        if not val:
            return queryset
        if val == 'needs_return_courier':
            return queryset.filter(
                status=LoanOrder.Status.RETURN_REQUESTED,
                return_courier_id='',
            )
        if val == 'returning':
            return queryset.filter(
                Q(status=LoanOrder.Status.RETURN_COURIER_ASSIGNED)
                | (~Q(return_courier_id='') & ~Q(status=LoanOrder.Status.COMPLETED))
            )
        if val == 'active':
            return queryset.filter(borrowed_books__isnull=False).exclude(
                status=LoanOrder.Status.COMPLETED
            ).distinct()
        if val == 'completed':
            return queryset.filter(status=LoanOrder.Status.COMPLETED)
        return queryset


class BuyerRoleFilter(admin.SimpleListFilter):
    title = 'Buyer role'
    parameter_name = 'buyer_role'

    def lookups(self, request, model_admin):
        return [
            ('member', 'Active Library Member (সদস্য)'),
            ('normal_user', 'Normal User — Purchase Only (সাধারণ ইউজার)'),
        ]

    def queryset(self, request, queryset):
        if self.value() == 'member':
            return queryset.filter(is_member_order=True)
        if self.value() == 'normal_user':
            return queryset.filter(is_member_order=False)
        return queryset


class OrderTypeFilter(admin.SimpleListFilter):
    title = 'Order type'
    parameter_name = 'order_type'

    def lookups(self, request, model_admin):
        return [
            ('loan_only', 'Loan Only'),
            ('purchase_only', 'New Book Purchase Only'),
            ('loan_and_purchase', 'Loan + New Book Purchase'),
        ]

    def queryset(self, request, queryset):
        val = self.value()
        if not val:
            return queryset
        qs = queryset.annotate(
            _b_cnt=Count('borrowed_books', distinct=True),
            _p_cnt=Count('purchased_items', distinct=True),
        )
        if val == 'loan_only':
            return qs.filter(_b_cnt__gt=0, _p_cnt=0)
        if val == 'purchase_only':
            return qs.filter(_b_cnt=0, _p_cnt__gt=0)
        if val == 'loan_and_purchase':
            return qs.filter(_b_cnt__gt=0, _p_cnt__gt=0)
        return queryset


class LoanOrderBookInline(admin.TabularInline):
    model = LoanOrderBook
    extra = 0
    verbose_name = 'Borrowed book'
    verbose_name_plural = 'Borrowed books (Loan)'
    readonly_fields = ('title_bn_snapshot', 'author_bn_snapshot', 'mrp_snapshot')
    fields = ('book', 'title_bn_snapshot', 'author_bn_snapshot', 'mrp_snapshot')


class PurchasedBookItemInline(admin.TabularInline):
    model = PurchasedBookItem
    extra = 0
    verbose_name = 'Purchased new book'
    verbose_name_plural = 'Purchased new books (৳0 extra delivery)'
    readonly_fields = ('title_bn_snapshot', 'unit_sale_price_bdt', 'quantity', 'subtotal_bdt', 'delivery_fee_bdt')
    fields = ('book', 'title_bn_snapshot', 'unit_sale_price_bdt', 'quantity', 'subtotal_bdt', 'delivery_fee_bdt')


class ReturnPickupRequestInline(BilingualChoicesAdminMixin, admin.StackedInline):
    model = ReturnPickupRequest
    extra = 0
    max_num = 1
    verbose_name = 'Return pickup request'
    verbose_name_plural = 'Return pickup request (Member requested return)'
    readonly_fields = ('created_at',)
    fields = ('status', 'pickup_address_bn', 'note_bn', 'created_at')


class LoanRenewalRequestInline(BilingualChoicesAdminMixin, admin.TabularInline):
    model = LoanRenewalRequest
    extra = 0
    verbose_name = 'Renewal request'
    verbose_name_plural = 'Loan renewal requests (set Status = Approved & Save to extend due date)'
    readonly_fields = ('created_at',)
    fields = ('requested_extra_days', 'status', 'note_bn', 'created_at')


PaymentMethodFilter = make_bilingual_filter('payment_method', 'Payment method', 'LoanOrder')
CourierZoneFilter = make_bilingual_filter('courier_zone', 'Courier zone', 'LoanOrder')


@admin.register(LoanOrder)
class LoanOrderAdmin(BilingualChoicesAdminMixin, admin.ModelAdmin):
    show_facets = admin.ShowFacets.ALWAYS
    list_display = (
        'order_code',
        'member_display',
        'buyer_role_badge',
        'order_type_badge',
        'books_summary',
        'stage_badge',
        'due_status_display',
        'total_payable_display',
        'ordered_at',
        'quick_next_action',
    )
    list_filter = (
        DueDateFilter,
        JourneyStageFilter,
        RenewalStatusFilter,
        ReturnCourierFilter,
        OrderTimeFilter,
        OrderTypeFilter,
        BuyerRoleFilter,
        PaymentMethodFilter,
        CourierZoneFilter,
    )
    date_hierarchy = 'ordered_at'
    search_fields = (
        'order_code',
        'user__full_name_bn',
        'user__phone',
        'user__email',
        'delivery_name_bn',
        'delivery_phone',
        'mfs_trx_id',
        'courier_tracking_info',
        'return_courier_id',
        'return_courier_info',
        'borrowed_books__title_bn_snapshot',
        'purchased_items__title_bn_snapshot',
    )
    readonly_fields = (
        'order_code',
        'buyer_role_badge',
        'journey_timeline_preview',
        'ordered_at',
        'dispatched_at',
        'delivered_at',
        'return_requested_at',
        'return_courier_assigned_at',
        'completed_at',
    )
    fieldsets = (
        ('Order & Journey Overview', {
            'fields': ('order_code', ('user', 'buyer_role_badge'), 'status', 'due_date', 'journey_timeline_preview'),
            'description': (
                '5-Step Flow: 1. Order Confirmed → 2. Dispatched (auto-activates Reading 5 days later with a 30-day window) → '
                '3. Reading Active (edit Due date directly or use +7d/+15d if member needs extra time) → '
                '4. Return Requested / Return Courier ID Set → 5. Returned to Library.'
            ),
        }),
        ('1 · Outbound Delivery (Library → Member)', {
            'fields': ('courier_zone', 'courier_tracking_info', 'dispatched_at', 'delivered_at'),
        }),
        ('2 · Return Courier ID & Library Receipt (Member → Library)', {
            'fields': (
                'return_courier_id',
                'return_courier_info',
                'return_requested_at',
                'return_courier_assigned_at',
                'completed_at',
            ),
            'description': (
                'Enter the Return Courier ID below and click Save — the member will immediately see this ID on their '
                'profile and write it on the return parcel. When books arrive back at the library, mark "Returned to Library" '
                'to restore book stock automatically.'
            ),
        }),
        ('Delivery Address & Payment Summary', {
            'fields': (
                ('delivery_name_bn', 'delivery_phone', 'delivery_whatsapp'),
                ('delivery_division_bn', 'delivery_district_bn', 'delivery_area_bn'),
                'delivery_address_line_bn',
                ('payment_method', 'mfs_provider', 'mfs_sender_phone', 'mfs_trx_id'),
                ('service_fee_bdt', 'courier_fee_bdt', 'buy_subtotal_bdt', 'total_payable_bdt'),
            ),
        }),
        ('Admin Notes & Timestamps', {
            'fields': ('admin_note', 'ordered_at'),
        }),
    )
    inlines = [
        LoanOrderBookInline,
        PurchasedBookItemInline,
        ReturnPickupRequestInline,
        LoanRenewalRequestInline,
    ]
    actions = (
        'action_mark_dispatched',
        'action_mark_delivered',
        'action_extend_7_days',
        'action_extend_15_days',
        'action_assign_return_courier',
        'action_mark_completed_restore_stock',
        'action_approve_pending_renewals',
    )

    def get_queryset(self, request):
        sync_auto_reading_orders()
        qs = super().get_queryset(request)
        return (
            qs.select_related('user', 'return_pickup')
            .prefetch_related('borrowed_books', 'purchased_items', 'renewal_requests')
            .annotate(
                _borrow_count=Count('borrowed_books', distinct=True),
                _buy_count=Count('purchased_items', distinct=True),
                _pending_renewals=Count(
                    'renewal_requests',
                    filter=Q(renewal_requests__status=LoanRenewalRequest.Status.PENDING),
                    distinct=True,
                ),
            )
        )

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        # For existing purchase-only orders (no borrowed books), show only 3 clean delivery stages
        if obj is not None and not obj.borrowed_books.exists() and 'status' in form.base_fields:
            form.base_fields['status'].label = 'Order status'
            form.base_fields['status'].choices = [
                (LoanOrder.Status.RECEIVED, 'Order Confirmed (অর্ডার গৃহীত হয়েছে)'),
                (LoanOrder.Status.DISPATCHED, 'Dispatched / On the Way (কুরিয়ারে পাঠানো হয়েছে)'),
                (LoanOrder.Status.COMPLETED, 'Delivered (ডেলিভারি সম্পন্ন)'),
            ]
        return form

    def changelist_view(self, request, extra_context=None):
        if request.method == 'POST' and '_advance_order' in request.POST:
            if not self.has_change_permission(request):
                raise PermissionDenied
            raw = (request.POST.get('_advance_order') or '').strip()
            parts = raw.split(':', 1)
            if len(parts) == 2 and parts[0].isdigit():
                order = LoanOrder.objects.filter(pk=int(parts[0])).first()
                target = parts[1]
                if order:
                    if target == 'dispatched':
                        mark_order_dispatched(order)
                        self.message_user(
                            request,
                            f'{order.order_code}: Dispatched (Step 2/5). Reading will auto-activate in {AUTO_READING_DELAY_DAYS} days.',
                            level=messages.SUCCESS,
                        )
                    elif target == 'delivered':
                        mark_order_delivered(order)
                        self.message_user(
                            request,
                            f'{order.order_code}: Reading Active (Step 3/5) — 30-day window started.',
                            level=messages.SUCCESS,
                        )
                    elif target == 'extend_7':
                        extend_order_due_date(order, 7)
                        self.message_user(
                            request,
                            f'{order.order_code}: Due date extended by +7 days (new due date: {order.due_date}).',
                            level=messages.SUCCESS,
                        )
                    elif target == 'extend_15':
                        extend_order_due_date(order, 15)
                        self.message_user(
                            request,
                            f'{order.order_code}: Due date extended by +15 days (new due date: {order.due_date}).',
                            level=messages.SUCCESS,
                        )
                    elif target == 'return_requested':
                        if order.status != LoanOrder.Status.COMPLETED:
                            order.status = LoanOrder.Status.RETURN_REQUESTED
                            if not order.return_requested_at:
                                order.return_requested_at = timezone.now()
                            order.save(update_fields=['status', 'return_requested_at'])
                            self.message_user(
                                request,
                                f'{order.order_code}: Moved to Return Requested (Step 4/5). Open order to set Return Courier ID.',
                                level=messages.SUCCESS,
                            )
                    elif target == 'return_courier_assigned':
                        assign_return_courier(order)
                        self.message_user(
                            request,
                            f'{order.order_code}: Return courier marked set (Step 4/5).',
                            level=messages.SUCCESS,
                        )
                    elif target == 'completed':
                        complete_order_and_restore_stock(order)
                        self.message_user(
                            request,
                            f'{order.order_code}: Books returned to library & stock restored (Step 5/5).',
                            level=messages.SUCCESS,
                        )
                    elif target == 'approve_renewals':
                        cnt = approve_pending_renewals_for_order(order)
                        self.message_user(
                            request,
                            f'{order.order_code}: Approved {cnt} renewal request(s) and extended due date.',
                            level=messages.SUCCESS,
                        )
            return HttpResponseRedirect(request.get_full_path())
        return super().changelist_view(request, extra_context=extra_context)

    def save_model(self, request, obj, form, change):
        old_status = None
        if change and obj.pk:
            old_status = LoanOrder.objects.filter(pk=obj.pk).values_list('status', flat=True).first()

        now = timezone.now()
        obj.return_courier_id = (obj.return_courier_id or '').strip()

        # If admin enters a Return Courier ID on an active loan, automatically mark Return Courier Set (Step 4)
        if obj.return_courier_id and obj.status in (
            LoanOrder.Status.DELIVERED,
            LoanOrder.Status.RETURN_REQUESTED,
        ):
            obj.status = LoanOrder.Status.RETURN_COURIER_ASSIGNED

        if obj.status == LoanOrder.Status.DISPATCHED and not obj.dispatched_at:
            obj.dispatched_at = now
        elif obj.status == LoanOrder.Status.DELIVERED:
            if not obj.dispatched_at:
                obj.dispatched_at = now
            if not obj.delivered_at:
                obj.delivered_at = now
            if not obj.due_date:
                obj.due_date = timezone.localdate() + timedelta(days=30)
        elif obj.status == LoanOrder.Status.RETURN_REQUESTED and not obj.return_requested_at:
            obj.return_requested_at = now
        elif obj.status == LoanOrder.Status.RETURN_COURIER_ASSIGNED:
            if not obj.return_requested_at:
                obj.return_requested_at = now
            if not obj.return_courier_assigned_at:
                obj.return_courier_assigned_at = now

        # If transitioning to COMPLETED manually from detail page, restore stock atomically
        transitioning_to_completed = (
            obj.status == LoanOrder.Status.COMPLETED and old_status != LoanOrder.Status.COMPLETED
        )
        if transitioning_to_completed:
            # Save other fields first while keeping old_status so complete_order_and_restore_stock runs stock restore
            if old_status:
                obj.status = old_status
                super().save_model(request, obj, form, change)
                complete_order_and_restore_stock(obj)
                obj.refresh_from_db()
                return

        super().save_model(request, obj, form, change)

        if obj.status == LoanOrder.Status.RETURN_COURIER_ASSIGNED:
            ReturnPickupRequest.objects.filter(order=obj).update(
                status=ReturnPickupRequest.Status.SCHEDULED
            )

    def save_formset(self, request, form, formset, change):
        if formset.model is LoanRenewalRequest:
            instances = formset.save(commit=False)
            for inst in instances:
                old_status = None
                if inst.pk:
                    old_status = LoanRenewalRequest.objects.filter(pk=inst.pk).values_list('status', flat=True).first()
                if inst.status == LoanRenewalRequest.Status.APPROVED and old_status != LoanRenewalRequest.Status.APPROVED:
                    if not inst.pk:
                        inst.status = LoanRenewalRequest.Status.PENDING
                        inst.save()
                    else:
                        inst.status = old_status or LoanRenewalRequest.Status.PENDING
                        inst.save()
                    approve_renewal_request(inst)
                else:
                    inst.save()
            for obj in formset.deleted_objects:
                obj.delete()
            formset.save_m2m()
            return
        super().save_formset(request, form, formset, change)

    @admin.display(description='Buyer', ordering='user__full_name_bn')
    def member_display(self, obj):
        name = obj.delivery_name_bn or (obj.user.full_name_bn if obj.user_id else '—')
        phone = obj.delivery_phone or (obj.user.phone if obj.user_id else '')
        return format_html(
            '<strong>{}</strong><br><span style="color:#64748b;font-size:11px;">{}</span>',
            name,
            phone,
        )

    @admin.display(description='Account Role', ordering='is_member_order')
    def buyer_role_badge(self, obj):
        if obj.is_member_order:
            return format_html(
                '<span style="display:inline-block;padding:2px 9px;border-radius:999px;'
                'font-size:11px;font-weight:700;color:#154131;background:#DCFCE7;border:1px solid #86EFAC;white-space:nowrap;">{}</span>',
                'Active Member',
            )
        return format_html(
            '<span style="display:inline-block;padding:2px 9px;border-radius:999px;'
            'font-size:11px;font-weight:600;color:#475569;background:#F1F5F9;border:1px solid #CBD5E1;white-space:nowrap;">{}</span>',
            'Normal User',
        )

    @admin.display(description='Type')
    def order_type_badge(self, obj):
        b_cnt = getattr(obj, '_borrow_count', obj.borrowed_books.count())
        p_cnt = getattr(obj, '_buy_count', obj.purchased_items.count())
        if b_cnt > 0 and p_cnt > 0:
            label, fg, bg = 'Loan + Buy', '#0F766E', '#CCFBF1'
        elif p_cnt > 0:
            label, fg, bg = 'Purchase', '#9A3412', '#FFEDD5'
        else:
            label, fg, bg = 'Loan', '#1E3A8A', '#DBEAFE'
        return format_html(
            '<span style="display:inline-block;padding:2px 8px;border-radius:999px;'
            'font-size:11px;font-weight:600;color:{};background:{};white-space:nowrap;">{}</span>',
            fg, bg, label,
        )

    @admin.display(description='Books & Requests')
    def books_summary(self, obj):
        b_cnt = getattr(obj, '_borrow_count', obj.borrowed_books.count())
        p_cnt = getattr(obj, '_buy_count', obj.purchased_items.count())
        pending_ren = getattr(obj, '_pending_renewals', 0)
        parts = []
        if b_cnt:
            parts.append(f'{b_cnt} loan')
        if p_cnt:
            parts.append(f'{p_cnt} bought')
        summary = ' · '.join(parts) or '—'

        extras = []
        if pending_ren:
            extras.append(
                format_html('<span style="color:#B45309;font-weight:600;">+{} renewal req</span>', pending_ren)
            )
        if obj.return_courier_id and obj.status != LoanOrder.Status.COMPLETED:
            extras.append(
                format_html('<span style="color:#6D28D9;font-weight:600;">Courier ID: {}</span>', obj.return_courier_id)
            )
        elif getattr(obj, 'return_pickup', None) and obj.status == LoanOrder.Status.RETURN_REQUESTED:
            extras.append(
                format_html('<span style="color:#B45309;font-weight:600;">Needs Courier ID</span>')
            )
        if extras:
            joined = format_html_join(' · ', '{}', ((item,) for item in extras))
            return format_html('{}<br><span style="font-size:11px;">{}</span>', summary, joined)
        return summary

    @admin.display(description='Journey Stage', ordering='status')
    def stage_badge(self, obj):
        b_cnt = getattr(obj, '_borrow_count', obj.borrowed_books.count())
        if b_cnt == 0:
            label, fg, bg = PURCHASE_ONLY_STAGE_META.get(obj.status, (obj.get_status_display(), '#334155', '#E2E8F0'))
        else:
            label, fg, bg = STAGE_META.get(obj.status, (obj.get_status_display(), '#334155', '#E2E8F0'))
        return format_html(
            '<span style="display:inline-block;padding:3px 10px;border-radius:999px;'
            'font-size:11px;font-weight:600;color:{};background:{};white-space:nowrap;">{}</span>',
            fg, bg, label,
        )

    @admin.display(description='Due Date', ordering='due_date')
    def due_status_display(self, obj):
        b_cnt = getattr(obj, '_borrow_count', obj.borrowed_books.count())
        if b_cnt == 0:
            return format_html('<span style="color:#64748b;font-size:11px;">{}</span>', 'Purchase only')
        if obj.status == LoanOrder.Status.COMPLETED:
            return format_html('<span style="color:#0F766E;font-size:12px;">{}</span>', 'Returned')
        if obj.status == LoanOrder.Status.RECEIVED:
            return format_html('<span style="color:#64748b;font-size:11px;">{}</span>', 'Starts 5d after dispatch')
        if obj.status == LoanOrder.Status.DISPATCHED and obj.dispatched_at:
            auto_date = timezone.localtime(obj.dispatched_at + timedelta(days=AUTO_READING_DELAY_DAYS)).date()
            days_until = max(0, (auto_date - timezone.localdate()).days)
            return format_html(
                '<span style="color:#1D4ED8;font-size:11px;font-weight:600;">Reading starts in {}d</span><br>'
                '<span style="color:#64748b;font-size:11px;">{}</span>',
                days_until, auto_date,
            )
        if not obj.due_date:
            return '—'
        days = obj.days_remaining
        if days is not None and days < 0:
            return format_html(
                '{}<br><span style="color:#DC2626;font-size:11px;font-weight:600;">Overdue {}d</span>',
                obj.due_date, abs(days),
            )
        if days is not None and days <= 5:
            return format_html(
                '{}<br><span style="color:#B45309;font-size:11px;font-weight:600;">{}d left</span>',
                obj.due_date, days,
            )
        return format_html(
            '{}<br><span style="color:#64748b;font-size:11px;">{}d left</span>',
            obj.due_date, days,
        )

    @admin.display(description='Payable', ordering='total_payable_bdt')
    def total_payable_display(self, obj):
        return f'৳{obj.total_payable_bdt}'

    @admin.display(description='Next Step')
    def quick_next_action(self, obj):
        btn_style = (
            'padding:3px 9px;border-radius:5px;border:1px solid #cbd5e1;'
            'background:#ffffff;color:#0f172a;font-size:11px;font-weight:600;'
            'cursor:pointer;white-space:nowrap;'
        )
        b_cnt = getattr(obj, '_borrow_count', obj.borrowed_books.count())
        if b_cnt == 0:
            if obj.status == LoanOrder.Status.RECEIVED:
                return format_html(
                    '<button type="submit" name="_advance_order" value="{}:dispatched" style="{}">Dispatch →</button>',
                    obj.pk, btn_style,
                )
            if obj.status == LoanOrder.Status.DISPATCHED:
                return format_html(
                    '<button type="submit" name="_advance_order" value="{}:completed" '
                    'style="{}background:#0F766E;color:#fff;border-color:#0F766E;">Mark Delivered ✓</button>',
                    obj.pk, btn_style,
                )
            return format_html('<span style="color:#0F766E;font-size:11px;font-weight:600;">{}</span>', '✓ Delivered')

        buttons = []
        if obj.status == LoanOrder.Status.RECEIVED:
            buttons.append(
                format_html(
                    '<button type="submit" name="_advance_order" value="{}:dispatched" style="{}">Dispatched →</button>',
                    obj.pk, btn_style,
                )
            )
        elif obj.status == LoanOrder.Status.DISPATCHED:
            buttons.append(
                format_html(
                    '<button type="submit" name="_advance_order" value="{}:delivered" style="{}">Activate Reading →</button>',
                    obj.pk, btn_style,
                )
            )
        elif obj.status == LoanOrder.Status.DELIVERED:
            buttons.append(
                format_html(
                    '<button type="submit" name="_advance_order" value="{}:extend_7" '
                    'style="{}margin-right:4px;" title="Extend due date by 7 days">+7d</button>'
                    '<button type="submit" name="_advance_order" value="{}:extend_15" '
                    'style="{}margin-right:4px;" title="Extend due date by 15 days">+15d</button>'
                    '<button type="submit" name="_advance_order" value="{}:return_requested" style="{}">Return →</button>',
                    obj.pk, btn_style, obj.pk, btn_style, obj.pk, btn_style,
                )
            )
        elif obj.status == LoanOrder.Status.RETURN_REQUESTED:
            buttons.append(
                format_html(
                    '<button type="submit" name="_advance_order" value="{}:completed" '
                    'style="{}background:#0F766E;color:#fff;border-color:#0F766E;">Returned ✓</button>',
                    obj.pk, btn_style,
                )
            )
        elif obj.status == LoanOrder.Status.RETURN_COURIER_ASSIGNED:
            buttons.append(
                format_html(
                    '<button type="submit" name="_advance_order" value="{}:completed" '
                    'style="{}background:#0F766E;color:#fff;border-color:#0F766E;">Returned to Library ✓</button>',
                    obj.pk, btn_style,
                )
            )
        else:
            buttons.append(format_html('<span style="color:#0F766E;font-size:11px;font-weight:600;">{}</span>', '✓ Done'))

        pending_ren = getattr(obj, '_pending_renewals', 0)
        if pending_ren and obj.status != LoanOrder.Status.COMPLETED:
            buttons.append(
                format_html(
                    '<button type="submit" name="_advance_order" value="{}:approve_renewals" '
                    'style="{}background:#FEF3C7;color:#92400E;border-color:#F59E0B;margin-left:4px;">Approve Renewal</button>',
                    obj.pk, btn_style,
                )
            )
        return format_html_join('', '{}', ((b,) for b in buttons))

    @admin.display(description='Journey Timeline (5 Steps)')
    def journey_timeline_preview(self, obj):
        if not obj or not obj.pk:
            return 'Timeline starts when order is created.'
        reading_sub = timezone.localtime(obj.delivered_at).strftime('%d %b, %I:%M %p') if obj.delivered_at else '—'
        if not obj.delivered_at and obj.status == LoanOrder.Status.DISPATCHED and obj.dispatched_at:
            auto_dt = timezone.localtime(obj.dispatched_at + timedelta(days=AUTO_READING_DELAY_DAYS))
            reading_sub = f'Auto: {auto_dt.strftime("%d %b")}'

        ret_ts = obj.return_courier_assigned_at or obj.return_requested_at
        ret_sub = timezone.localtime(ret_ts).strftime('%d %b, %I:%M %p') if ret_ts else '—'
        if obj.return_courier_id:
            ret_sub = f'ID: {obj.return_courier_id}'

        steps = [
            (1, 'Order Confirmed', timezone.localtime(obj.ordered_at).strftime('%d %b, %I:%M %p') if obj.ordered_at else '—'),
            (2, 'Dispatched', timezone.localtime(obj.dispatched_at).strftime('%d %b, %I:%M %p') if obj.dispatched_at else '—'),
            (3, 'Reading Active', reading_sub),
            (4, 'Return & Courier', ret_sub),
            (5, 'Returned', timezone.localtime(obj.completed_at).strftime('%d %b, %I:%M %p') if obj.completed_at else '—'),
        ]
        current = obj.step_index
        rows = []
        for idx, label, sub_str in steps:
            if idx < current or (idx == 5 and current == 5):
                bg, fg, border = '#DCFCE7', '#166534', '#86EFAC'
            elif idx == current:
                bg, fg, border = '#DBEAFE', '#1E40AF', '#60A5FA'
            else:
                bg, fg, border = '#F8FAFC', '#94A3B8', '#E2E8F0'
            rows.append((bg, fg, border, idx, label, sub_str))
        cells_html = format_html_join(
            '',
            '<div style="flex:1;min-width:110px;padding:8px 10px;border-radius:6px;'
            'background:{};color:{};border:1px solid {};font-size:12px;">'
            '<div style="font-weight:700;">{}. {}</div>'
            '<div style="font-size:11px;opacity:.85;margin-top:2px;">{}</div>'
            '</div>',
            rows,
        )
        return format_html(
            '<div style="display:flex;flex-wrap:wrap;gap:6px;margin:4px 0;">{}</div>',
            cells_html,
        )

    @admin.action(description='Step 2 · Mark Dispatched (auto-activates Reading in 5 days)')
    def action_mark_dispatched(self, request, queryset):
        count = 0
        for order in queryset.exclude(status=LoanOrder.Status.COMPLETED):
            mark_order_dispatched(order)
            count += 1
        self.message_user(
            request,
            f'Marked {count} order(s) as Dispatched. Reading will auto-activate after {AUTO_READING_DELAY_DAYS} days.',
            level=messages.SUCCESS,
        )

    @admin.action(description='Step 3 · Activate Reading immediately (start 30-day window)')
    def action_mark_delivered(self, request, queryset):
        count = 0
        for order in queryset.exclude(status=LoanOrder.Status.COMPLETED):
            mark_order_delivered(order)
            count += 1
        self.message_user(request, f'Activated Reading (30-day due date) on {count} order(s).', level=messages.SUCCESS)

    @admin.action(description='Extend due date by +7 days (Manual / Phone Call)')
    def action_extend_7_days(self, request, queryset):
        count = 0
        for order in queryset.exclude(status=LoanOrder.Status.COMPLETED):
            extend_order_due_date(order, 7)
            count += 1
        self.message_user(request, f'Extended due date by +7 days on {count} order(s).', level=messages.SUCCESS)

    @admin.action(description='Extend due date by +15 days (Manual / Phone Call)')
    def action_extend_15_days(self, request, queryset):
        count = 0
        for order in queryset.exclude(status=LoanOrder.Status.COMPLETED):
            extend_order_due_date(order, 15)
            count += 1
        self.message_user(request, f'Extended due date by +15 days on {count} order(s).', level=messages.SUCCESS)

    @admin.action(description='Step 4 · Mark Return Courier Set for selected orders')
    def action_assign_return_courier(self, request, queryset):
        count = 0
        for order in queryset.exclude(status=LoanOrder.Status.COMPLETED):
            assign_return_courier(order)
            count += 1
        self.message_user(request, f'Marked return courier set for {count} order(s).', level=messages.SUCCESS)

    @admin.action(description='Step 5 · Mark Returned to Library & restore book stock')
    def action_mark_completed_restore_stock(self, request, queryset):
        count = 0
        for order in queryset.exclude(status=LoanOrder.Status.COMPLETED):
            complete_order_and_restore_stock(order)
            count += 1
        self.message_user(
            request,
            f'Completed {count} order(s) and restored borrowed book stock.',
            level=messages.SUCCESS,
        )

    @admin.action(description='Approve all pending renewal requests on selected orders')
    def action_approve_pending_renewals(self, request, queryset):
        total = 0
        for order in queryset.exclude(status=LoanOrder.Status.COMPLETED):
            total += approve_pending_renewals_for_order(order)
        self.message_user(
            request,
            f'Approved {total} pending renewal request(s) and extended due date(s).',
            level=messages.SUCCESS,
        )
