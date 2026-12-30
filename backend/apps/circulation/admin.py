from datetime import date, timedelta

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
    deduct_stock_for_reopened_order,
    extend_order_due_date,
    mark_order_delivered,
    mark_order_dispatched,
    restore_stock_for_unreturned_order,
    sync_auto_reading_orders,
)
from apps.core.admin_mixins import (
    BilingualChoicesAdminMixin,
    make_bilingual_filter,
)

STAGE_META = {
    LoanOrder.Status.RECEIVED: ('1/6 · Order Confirmed', '#475569', '#F1F5F9'),
    LoanOrder.Status.DISPATCHED: ('2/6 · Dispatched', '#1D4ED8', '#DBEAFE'),
    LoanOrder.Status.DELIVERED: ('3/6 · Delivered', '#15803D', '#DCFCE7'),
    LoanOrder.Status.RETURN_REQUESTED: ('4/6 · Return Request', '#B45309', '#FEF3C7'),
    LoanOrder.Status.RETURN_COURIER_ASSIGNED: ('5/6 · Return Courier Set', '#6D28D9', '#EDE9FE'),
    LoanOrder.Status.COMPLETED: ('6/6 · Returned to Library', '#0F766E', '#CCFBF1'),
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
            (LoanOrder.Status.DISPATCHED, '2 · Dispatched (Auto-delivered after 5d)'),
            (LoanOrder.Status.DELIVERED, '3 · Delivered (30d count)'),
            (LoanOrder.Status.RETURN_REQUESTED, '4 · Return Request'),
            (LoanOrder.Status.RETURN_COURIER_ASSIGNED, '5 · Return Courier Set'),
            (LoanOrder.Status.COMPLETED, '6 · Returned to Library'),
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


class DateBoundFilter(admin.SimpleListFilter):
    """Hidden SimpleListFilter accepting YYYY-MM-DD date range bounds from the top Advanced Filter Bar."""
    title = ''
    parameter_name = ''
    lookup_expr = ''

    def has_output(self):
        return False

    def lookups(self, request, model_admin):
        return []

    def queryset(self, request, queryset):
        raw = (self.value() or '').strip()
        if not raw:
            return queryset
        try:
            dt = date.fromisoformat(raw)
        except ValueError:
            return queryset
        return queryset.filter(**{self.lookup_expr: dt})


class OrderedFromFilter(DateBoundFilter):
    title = 'Ordered from'
    parameter_name = 'ordered_from'
    lookup_expr = 'ordered_at__date__gte'


class OrderedToFilter(DateBoundFilter):
    title = 'Ordered to'
    parameter_name = 'ordered_to'
    lookup_expr = 'ordered_at__date__lte'


class DueFromFilter(DateBoundFilter):
    title = 'Due from'
    parameter_name = 'due_from'
    lookup_expr = 'due_date__gte'


class DueToFilter(DateBoundFilter):
    title = 'Due to'
    parameter_name = 'due_to'
    lookup_expr = 'due_date__lte'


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
    change_list_template = 'admin/circulation/loanorder/change_list.html'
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
        OrderedFromFilter,
        OrderedToFilter,
        DueFromFilter,
        DueToFilter,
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
            'fields': (
                ('order_code', 'user', 'buyer_role_badge'),
                ('status', 'due_date'),
                'journey_timeline_preview',
            ),
        }),
        ('Delivery Address & Courier', {
            'fields': (
                ('delivery_name_bn', 'delivery_phone', 'delivery_whatsapp'),
                ('delivery_division_bn', 'delivery_district_bn', 'delivery_area_bn'),
                'delivery_address_line_bn',
                ('courier_tracking_info', 'return_courier_id', 'courier_zone'),
            ),
            'description': (
                'Sending courier ID is for your outbound record. Entering a Return courier ID and clicking Save '
                'immediately shows it on the member profile to write on the return parcel.'
            ),
        }),
        ('Payment & Fees', {
            'fields': (
                ('payment_method', 'mfs_provider', 'mfs_sender_phone', 'mfs_trx_id'),
                ('service_fee_bdt', 'courier_fee_bdt', 'buy_subtotal_bdt', 'total_payable_bdt'),
            ),
        }),
        ('Notes & Detailed Timestamps', {
            'classes': ('collapse',),
            'fields': (
                'admin_note',
                ('ordered_at', 'dispatched_at', 'delivered_at'),
                ('return_requested_at', 'return_courier_assigned_at', 'completed_at'),
            ),
        }),
    )
    inlines = [
        LoanOrderBookInline,
        PurchasedBookItemInline,
        ReturnPickupRequestInline,
        LoanRenewalRequestInline,
    ]
    actions = ()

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
        if 'courier_tracking_info' in form.base_fields:
            form.base_fields['courier_tracking_info'].label = 'Sending courier ID'
            form.base_fields['courier_tracking_info'].help_text = 'Library → Member parcel / courier ID.'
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
                            f'{order.order_code}: Dispatched (Step 2/6). Delivered will auto-trigger in {AUTO_READING_DELAY_DAYS} days.',
                            level=messages.SUCCESS,
                        )
                    elif target == 'delivered':
                        mark_order_delivered(order)
                        self.message_user(
                            request,
                            f'{order.order_code}: Marked Delivered (Step 3/6) — 30-day window started.',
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
                                f'{order.order_code}: Moved to Return Request (Step 4/6). Open order to set Return Courier ID.',
                                level=messages.SUCCESS,
                            )
                    elif target == 'return_courier_assigned':
                        assign_return_courier(order)
                        self.message_user(
                            request,
                            f'{order.order_code}: Return Courier Set (Step 5/6).',
                            level=messages.SUCCESS,
                        )
                    elif target == 'completed':
                        complete_order_and_restore_stock(order)
                        self.message_user(
                            request,
                            f'{order.order_code}: Returned to Library & stock restored (Step 6/6).',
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

        sync_auto_reading_orders()
        extra_context = extra_context or {}
        extra_context['adv_filter'] = self._build_advanced_filter_context(request)
        return super().changelist_view(request, extra_context=extra_context)

    def _build_advanced_filter_context(self, request):
        today = timezone.localdate()
        all_qs = LoanOrder.objects.all()
        active_loans = all_qs.filter(borrowed_books__isnull=False).exclude(
            status=LoanOrder.Status.COMPLETED
        ).distinct()
        pending_ren_sub = LoanRenewalRequest.objects.filter(
            order_id=OuterRef('pk'),
            status=LoanRenewalRequest.Status.PENDING,
        )

        counts = {
            'all': all_qs.count(),
            'received': all_qs.filter(status=LoanOrder.Status.RECEIVED).count(),
            'dispatched': all_qs.filter(status=LoanOrder.Status.DISPATCHED).count(),
            'delivered': all_qs.filter(status=LoanOrder.Status.DELIVERED).count(),
            'overdue': active_loans.filter(due_date__lt=today).count(),
            'needs_call': active_loans.filter(
                status=LoanOrder.Status.DELIVERED,
                due_date__lte=today + timedelta(days=3),
            ).exclude(Exists(pending_ren_sub)).count(),
            'pending_renewal': all_qs.filter(Exists(pending_ren_sub)).count(),
            'needs_courier_id': all_qs.filter(
                status=LoanOrder.Status.RETURN_REQUESTED,
                return_courier_id='',
            ).count(),
            'returning': all_qs.filter(
                Q(status=LoanOrder.Status.RETURN_COURIER_ASSIGNED)
                | (~Q(return_courier_id='') & ~Q(status=LoanOrder.Status.COMPLETED))
            ).count(),
            'completed': all_qs.filter(status=LoanOrder.Status.COMPLETED).count(),
        }

        param_keys = (
            'q', 'stage', 'due_status', 'renewal', 'attention',
            'order_type', 'buyer_role', 'time_range',
            'ordered_from', 'ordered_to', 'due_from', 'due_to',
            'payment_method', 'courier_zone', 'o',
        )
        vals = {k: (request.GET.get(k) or '').strip() for k in param_keys}
        more_keys = (
            'order_type', 'buyer_role', 'time_range',
            'ordered_from', 'ordered_to', 'due_from', 'due_to',
            'payment_method', 'courier_zone',
        )
        more_active_count = sum(1 for k in more_keys if vals[k])
        has_active = any(vals[k] for k in param_keys if k != 'o')

        return {
            'counts': counts,
            'vals': vals,
            'has_active': has_active,
            'more_active_count': more_active_count,
            'stage_choices': [
                (LoanOrder.Status.RECEIVED, '1 · Order Confirmed'),
                (LoanOrder.Status.DISPATCHED, '2 · Dispatched'),
                (LoanOrder.Status.DELIVERED, '3 · Delivered'),
                (LoanOrder.Status.RETURN_REQUESTED, '4 · Return Request'),
                (LoanOrder.Status.RETURN_COURIER_ASSIGNED, '5 · Return Courier Set'),
                (LoanOrder.Status.COMPLETED, '6 · Returned to Library'),
            ],
            'due_choices': [
                ('overdue', 'Overdue (মেয়াদ উত্তীর্ণ)'),
                ('due_today', 'Due Today (আজ শেষ দিন)'),
                ('due_3d', 'Due Within 3 Days'),
                ('due_7d', 'Due Within 7 Days'),
                ('needs_call', 'Needs Call (Due ≤ 3d · No Return/Renewal)'),
                ('not_started', 'Reading Not Started Yet'),
            ],
            'renewal_choices': [
                ('pending', 'Pending Renewal (সময় বাড়াতে চায়)'),
                ('approved', 'Approved Renewal'),
                ('none', 'No Renewal Request'),
            ],
            'return_choices': [
                ('needs_return_courier', 'Needs Return Courier ID'),
                ('returning', 'Return Courier ID Set'),
                ('active', 'All Active Loans'),
                ('completed', 'Returned to Library'),
            ],
            'order_type_choices': [
                ('loan_only', 'Loan Only'),
                ('purchase_only', 'New Book Purchase Only'),
                ('loan_and_purchase', 'Loan + New Book Purchase'),
            ],
            'buyer_role_choices': [
                ('member', 'Active Library Member'),
                ('normal_user', 'Normal User'),
            ],
            'time_choices': [
                ('today', 'Today'),
                ('yesterday', 'Yesterday'),
                ('last_7_days', 'Last 7 days'),
                ('last_30_days', 'Last 30 days'),
                ('this_month', 'This month'),
                ('last_month', 'Last month'),
            ],
            'payment_choices': [
                (LoanOrder.PaymentMethod.COD, 'Cash on Delivery (COD)'),
                (LoanOrder.PaymentMethod.MFS, 'Mobile Banking (MFS)'),
            ],
            'zone_choices': [
                (LoanOrder.CourierZone.DHAKA_INSIDE, 'Inside Dhaka'),
                (LoanOrder.CourierZone.DHAKA_OUTSIDE, 'Outside Dhaka'),
            ],
        }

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

        # If reopening a COMPLETED order back to an active stage, re-deduct borrowed copies to keep stock exact
        reopening_from_completed = (
            old_status == LoanOrder.Status.COMPLETED and obj.status != LoanOrder.Status.COMPLETED
        )
        if reopening_from_completed:
            obj.completed_at = None
            super().save_model(request, obj, form, change)
            deduct_stock_for_reopened_order(obj)
            return

        super().save_model(request, obj, form, change)

        if obj.status == LoanOrder.Status.RETURN_COURIER_ASSIGNED:
            ReturnPickupRequest.objects.filter(order=obj).update(
                status=ReturnPickupRequest.Status.SCHEDULED
            )

    def delete_model(self, request, obj):
        restore_stock_for_unreturned_order(obj)
        super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        for order in queryset.exclude(status=LoanOrder.Status.COMPLETED):
            restore_stock_for_unreturned_order(order)
        super().delete_queryset(request, queryset)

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
            if obj.status == LoanOrder.Status.DISPATCHED and obj.dispatched_at:
                auto_date = timezone.localtime(obj.dispatched_at + timedelta(days=AUTO_READING_DELAY_DAYS)).date()
                days_until = max(0, (auto_date - timezone.localdate()).days)
                return format_html(
                    '<span style="color:#1D4ED8;font-size:11px;font-weight:600;">Delivered in {}d</span><br>'
                    '<span style="color:#64748b;font-size:11px;">{}</span>',
                    days_until, auto_date,
                )
            if obj.status in (LoanOrder.Status.DELIVERED, LoanOrder.Status.COMPLETED):
                return format_html('<span style="color:#0F766E;font-size:12px;">{}</span>', 'Delivered')
            return format_html('<span style="color:#64748b;font-size:11px;">{}</span>', 'Purchase only')
        if obj.status == LoanOrder.Status.COMPLETED:
            return format_html('<span style="color:#0F766E;font-size:12px;">{}</span>', 'Returned')
        if obj.status == LoanOrder.Status.RECEIVED:
            return format_html('<span style="color:#64748b;font-size:11px;">{}</span>', 'Starts 5d after dispatch')
        if obj.status == LoanOrder.Status.DISPATCHED and obj.dispatched_at:
            auto_date = timezone.localtime(obj.dispatched_at + timedelta(days=AUTO_READING_DELAY_DAYS)).date()
            days_until = max(0, (auto_date - timezone.localdate()).days)
            return format_html(
                '<span style="color:#1D4ED8;font-size:11px;font-weight:600;">Delivered in {}d</span><br>'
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
                    '<button type="submit" name="_advance_order" value="{}:delivered" style="{}">Mark Delivered →</button>',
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
                    '<button type="submit" name="_advance_order" value="{}:return_requested" style="{}">Return Req →</button>',
                    obj.pk, btn_style, obj.pk, btn_style, obj.pk, btn_style,
                )
            )
        elif obj.status == LoanOrder.Status.RETURN_REQUESTED:
            buttons.append(
                format_html(
                    '<button type="submit" name="_advance_order" value="{}:return_courier_assigned" '
                    'style="{}background:#6D28D9;color:#fff;border-color:#6D28D9;">Courier Set →</button>',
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

    @admin.display(description='Journey Timeline')
    def journey_timeline_preview(self, obj):
        if not obj or not obj.pk:
            return 'Timeline starts when order is created.'
        sending_raw = (obj.courier_tracking_info or '').strip()
        is_placeholder_sending = (
            not sending_raw
            or sending_raw == 'কুরিয়ার বুকিং প্রক্রিয়াধীন'
            or sending_raw.startswith('কুরিয়ারে পাঠানো হয়েছে')
        )
        dispatched_ts = (
            timezone.localtime(obj.dispatched_at).strftime('%d %b, %I:%M %p')
            if obj.dispatched_at else '—'
        )
        sending_id_line = '' if is_placeholder_sending else f'ID: {sending_raw}'

        # Purchase-only orders use a clean 3-step timeline (Confirmed -> Dispatched -> Delivered after 5d)
        if not obj.borrowed_books.exists():
            done_ts = obj.completed_at or obj.delivered_at
            delivered_ts = timezone.localtime(done_ts).strftime('%d %b, %I:%M %p') if done_ts else '—'
            if not done_ts and obj.status == LoanOrder.Status.DISPATCHED and obj.dispatched_at:
                auto_dt = timezone.localtime(obj.dispatched_at + timedelta(days=AUTO_READING_DELAY_DAYS))
                delivered_ts = f'Auto: {auto_dt.strftime("%d %b")}'

            steps = [
                (1, 'Order Confirmed', timezone.localtime(obj.ordered_at).strftime('%d %b, %I:%M %p') if obj.ordered_at else '—', ''),
                (2, 'Dispatched', dispatched_ts, sending_id_line),
                (3, 'Delivered', delivered_ts, ''),
            ]
            current = 1 if obj.status == LoanOrder.Status.RECEIVED else (2 if obj.status == LoanOrder.Status.DISPATCHED else 3)
            max_step = 3
        else:
            delivered_ts = timezone.localtime(obj.delivered_at).strftime('%d %b, %I:%M %p') if obj.delivered_at else '—'
            if not obj.delivered_at and obj.status == LoanOrder.Status.DISPATCHED and obj.dispatched_at:
                auto_dt = timezone.localtime(obj.dispatched_at + timedelta(days=AUTO_READING_DELAY_DAYS))
                delivered_ts = f'Auto: {auto_dt.strftime("%d %b")}'

            courier_ts = (
                timezone.localtime(obj.return_courier_assigned_at).strftime('%d %b, %I:%M %p')
                if obj.return_courier_assigned_at else '—'
            )
            return_id_line = f'ID: {obj.return_courier_id}' if obj.return_courier_id else ''

            steps = [
                (1, 'Order Confirmed', timezone.localtime(obj.ordered_at).strftime('%d %b, %I:%M %p') if obj.ordered_at else '—', ''),
                (2, 'Dispatched', dispatched_ts, sending_id_line),
                (3, 'Delivered', delivered_ts, ''),
                (4, 'Return Request', timezone.localtime(obj.return_requested_at).strftime('%d %b, %I:%M %p') if obj.return_requested_at else '—', ''),
                (5, 'Return Courier Set', courier_ts, return_id_line),
                (6, 'Returned to Library', timezone.localtime(obj.completed_at).strftime('%d %b, %I:%M %p') if obj.completed_at else '—', ''),
            ]
            current = obj.step_index
            max_step = 6

        cells = []
        for idx, label, ts_str, extra_line in steps:
            if idx < current or (idx == max_step and current == max_step):
                bg, fg, border = '#DCFCE7', '#166534', '#86EFAC'
            elif idx == current:
                bg, fg, border = '#DBEAFE', '#1E40AF', '#60A5FA'
            else:
                bg, fg, border = '#F8FAFC', '#94A3B8', '#E2E8F0'
            extra_html = (
                format_html('<div style="font-size:11px;font-weight:700;margin-top:2px;">{}</div>', extra_line)
                if extra_line else ''
            )
            cells.append(
                format_html(
                    '<div style="flex:1;min-width:105px;padding:8px 10px;border-radius:6px;'
                    'background:{};color:{};border:1px solid {};font-size:12px;">'
                    '<div style="font-weight:700;">{}. {}</div>'
                    '<div style="font-size:11px;opacity:.85;margin-top:2px;">{}</div>'
                    '{}'
                    '</div>',
                    bg, fg, border, idx, label, ts_str, extra_html,
                )
            )
        return format_html(
            '<div style="display:flex;flex-wrap:wrap;gap:6px;margin:4px 0;">{}</div>',
            format_html_join('', '{}', ((c,) for c in cells)),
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
