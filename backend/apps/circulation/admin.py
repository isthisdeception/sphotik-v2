from datetime import timedelta

from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Exists, OuterRef, Q
from django.http import HttpResponseRedirect
from django.utils import timezone
from django.utils.html import format_html, format_html_join

from apps.circulation.models import (
    GuestBookOrder,
    LoanOrder,
    LoanOrderBook,
    LoanRenewalRequest,
    PurchasedBookItem,
    ReturnPickupRequest,
)
from apps.circulation.services import (
    approve_pending_renewals_for_order,
    approve_renewal_request,
    assign_return_courier,
    complete_order_and_restore_stock,
    mark_order_delivered,
    mark_order_dispatched,
)
from apps.core.admin_mixins import (
    BilingualChoicesAdminMixin,
    make_bilingual_filter,
)

STAGE_META = {
    LoanOrder.Status.RECEIVED: ('1/6 · Confirmed', '#475569', '#F1F5F9'),
    LoanOrder.Status.DISPATCHED: ('2/6 · Dispatched', '#1D4ED8', '#DBEAFE'),
    LoanOrder.Status.DELIVERED: ('3/6 · Reading', '#15803D', '#DCFCE7'),
    LoanOrder.Status.RETURN_REQUESTED: ('4/6 · Return Requested', '#B45309', '#FEF3C7'),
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
            (LoanOrder.Status.DISPATCHED, '2 · Dispatched (Sent)'),
            (LoanOrder.Status.DELIVERED, '3 · Received / Reading'),
            (LoanOrder.Status.RETURN_REQUESTED, '4 · Return Requested'),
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


class WorkflowAttentionFilter(admin.SimpleListFilter):
    title = 'Action / Status'
    parameter_name = 'attention'

    def lookups(self, request, model_admin):
        return [
            ('active', 'All Active (Not Returned)'),
            ('needs_dispatch', 'Needs Dispatch (Send Books)'),
            ('in_transit', 'On the Way to Member'),
            ('reading', 'Currently Reading'),
            ('overdue', 'Overdue (Past Due Date)'),
            ('due_soon', 'Due Within 5 Days'),
            ('needs_return_courier', 'Return Requested (Set Courier)'),
            ('returning', 'Return Courier Set (Coming Back)'),
            ('pending_renewal', 'Has Pending Renewal Request'),
            ('completed', 'Returned to Library (Completed)'),
        ]

    def queryset(self, request, queryset):
        val = self.value()
        if not val:
            return queryset
        today = timezone.localdate()
        if val == 'active':
            return queryset.exclude(status=LoanOrder.Status.COMPLETED)
        if val == 'needs_dispatch':
            return queryset.filter(status=LoanOrder.Status.RECEIVED)
        if val == 'in_transit':
            return queryset.filter(status=LoanOrder.Status.DISPATCHED)
        if val == 'reading':
            return queryset.filter(status=LoanOrder.Status.DELIVERED)
        if val == 'overdue':
            return queryset.exclude(status=LoanOrder.Status.COMPLETED).filter(due_date__lt=today)
        if val == 'due_soon':
            return queryset.exclude(status=LoanOrder.Status.COMPLETED).filter(
                due_date__gte=today,
                due_date__lte=today + timedelta(days=5),
            )
        if val == 'needs_return_courier':
            return queryset.filter(status=LoanOrder.Status.RETURN_REQUESTED)
        if val == 'returning':
            return queryset.filter(status=LoanOrder.Status.RETURN_COURIER_ASSIGNED)
        if val == 'pending_renewal':
            pending_qs = LoanRenewalRequest.objects.filter(
                order_id=OuterRef('pk'),
                status=LoanRenewalRequest.Status.PENDING,
            )
            return queryset.filter(Exists(pending_qs))
        if val == 'completed':
            return queryset.filter(status=LoanOrder.Status.COMPLETED)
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
    fields = ('status', 'preferred_date', 'time_slot_bn', 'pickup_address_bn', 'note_bn', 'created_at')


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
    list_display = (
        'order_code',
        'member_display',
        'order_type_badge',
        'books_summary',
        'stage_badge',
        'due_status_display',
        'total_payable_display',
        'ordered_at',
        'quick_next_action',
    )
    list_filter = (
        JourneyStageFilter,
        WorkflowAttentionFilter,
        OrderTimeFilter,
        OrderTypeFilter,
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
        'return_courier_info',
        'borrowed_books__title_bn_snapshot',
        'purchased_items__title_bn_snapshot',
    )
    readonly_fields = (
        'order_code',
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
            'fields': ('order_code', 'user', 'status', 'due_date', 'journey_timeline_preview'),
        }),
        ('1 · Outbound Delivery (Library → Member)', {
            'fields': ('courier_zone', 'courier_tracking_info', 'dispatched_at', 'delivered_at'),
        }),
        ('2 · Return Courier & Library Receipt (Member → Library)', {
            'fields': (
                'return_requested_at',
                'return_courier_info',
                'return_courier_assigned_at',
                'completed_at',
            ),
            'description': (
                'When member requests return, enter return courier details and set Journey stage '
                'to "5 · Return Courier Set (ফেরত কুরিয়ার নির্ধারিত)". When books arrive back at library, mark '
                '"6 · Returned to Library (লাইব্রেরিতে ফেরত সম্পন্ন)" to restore book stock automatically.'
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
        'action_assign_return_courier',
        'action_mark_completed_restore_stock',
        'action_approve_pending_renewals',
    )

    def get_queryset(self, request):
        qs = super().get_queryset(request).filter(is_member_order=True)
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
                            f'{order.order_code}: Books marked Dispatched (Stage 2/6).',
                            level=messages.SUCCESS,
                        )
                    elif target == 'delivered':
                        mark_order_delivered(order)
                        self.message_user(
                            request,
                            f'{order.order_code}: Marked Received by member — 30-day reading window started (Stage 3/6).',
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
                                f'{order.order_code}: Moved to Return Requested (Stage 4/6).',
                                level=messages.SUCCESS,
                            )
                    elif target == 'return_courier_assigned':
                        assign_return_courier(order)
                        self.message_user(
                            request,
                            f'{order.order_code}: Return courier assigned (Stage 5/6).',
                            level=messages.SUCCESS,
                        )
                    elif target == 'completed':
                        complete_order_and_restore_stock(order)
                        self.message_user(
                            request,
                            f'{order.order_code}: Books returned to library & stock restored (Stage 6/6).',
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

    @admin.display(description='Member', ordering='user__full_name_bn')
    def member_display(self, obj):
        name = obj.delivery_name_bn or (obj.user.full_name_bn if obj.user_id else '—')
        phone = obj.delivery_phone or (obj.user.phone if obj.user_id else '')
        return format_html(
            '<strong>{}</strong><br><span style="color:#64748b;font-size:11px;">{}</span>',
            name,
            phone,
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
        ret = getattr(obj, 'return_pickup', None)
        if ret and obj.status in (LoanOrder.Status.RETURN_REQUESTED, LoanOrder.Status.RETURN_COURIER_ASSIGNED):
            extras.append(
                format_html('<span style="color:#6D28D9;">Pickup: {}</span>', ret.preferred_date)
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
                    '<button type="submit" name="_advance_order" value="{}:dispatched" style="{}">Send Books →</button>',
                    obj.pk, btn_style,
                )
            )
        elif obj.status == LoanOrder.Status.DISPATCHED:
            buttons.append(
                format_html(
                    '<button type="submit" name="_advance_order" value="{}:delivered" style="{}">Mark Received →</button>',
                    obj.pk, btn_style,
                )
            )
        elif obj.status == LoanOrder.Status.DELIVERED:
            buttons.append(
                format_html(
                    '<button type="submit" name="_advance_order" value="{}:return_requested" style="{}">Return Req →</button>',
                    obj.pk, btn_style,
                )
            )
        elif obj.status == LoanOrder.Status.RETURN_REQUESTED:
            buttons.append(
                format_html(
                    '<button type="submit" name="_advance_order" value="{}:return_courier_assigned" '
                    'style="{}background:#6D28D9;color:#fff;border-color:#6D28D9;">Set Return Courier →</button>',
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
        steps = [
            (1, 'Confirmed', obj.ordered_at),
            (2, 'Dispatched', obj.dispatched_at),
            (3, 'Reading', obj.delivered_at),
            (4, 'Return Req', obj.return_requested_at),
            (5, 'Return Courier', obj.return_courier_assigned_at),
            (6, 'Returned', obj.completed_at),
        ]
        current = obj.step_index
        rows = []
        for idx, label, ts in steps:
            if idx < current or (idx == 6 and current == 6):
                bg, fg, border = '#DCFCE7', '#166534', '#86EFAC'
            elif idx == current:
                bg, fg, border = '#DBEAFE', '#1E40AF', '#60A5FA'
            else:
                bg, fg, border = '#F8FAFC', '#94A3B8', '#E2E8F0'
            ts_str = timezone.localtime(ts).strftime('%d %b, %I:%M %p') if ts else '—'
            rows.append((bg, fg, border, idx, label, ts_str))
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

    @admin.action(description='Stage 2 · Dispatch selected orders (Send Books)')
    def action_mark_dispatched(self, request, queryset):
        count = 0
        for order in queryset.exclude(status=LoanOrder.Status.COMPLETED):
            mark_order_dispatched(order)
            count += 1
        self.message_user(request, f'Marked {count} order(s) as Dispatched.', level=messages.SUCCESS)

    @admin.action(description='Stage 3 · Mark selected as Received by Member (start 30-day window)')
    def action_mark_delivered(self, request, queryset):
        count = 0
        for order in queryset.exclude(status=LoanOrder.Status.COMPLETED):
            mark_order_delivered(order)
            count += 1
        self.message_user(request, f'Marked {count} order(s) as Delivered with 30-day due date.', level=messages.SUCCESS)

    @admin.action(description='Stage 5 · Set Return Courier for selected orders')
    def action_assign_return_courier(self, request, queryset):
        count = 0
        for order in queryset.exclude(status=LoanOrder.Status.COMPLETED):
            assign_return_courier(order)
            count += 1
        self.message_user(request, f'Assigned return courier for {count} order(s).', level=messages.SUCCESS)

    @admin.action(description='Stage 6 · Mark Returned to Library & restore book stock')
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


class GuestOrderStageFilter(admin.SimpleListFilter):
    title = 'Order status'
    parameter_name = 'guest_stage'

    def lookups(self, request, model_admin):
        return [
            (LoanOrder.Status.RECEIVED, '1 · Order Confirmed (Needs Dispatch)'),
            (LoanOrder.Status.DISPATCHED, '2 · Dispatched (On the Way)'),
            (LoanOrder.Status.COMPLETED, '3 · Delivered (Completed)'),
        ]

    def queryset(self, request, queryset):
        val = self.value()
        if not val:
            return queryset
        if val == LoanOrder.Status.COMPLETED:
            return queryset.filter(status__in=[LoanOrder.Status.DELIVERED, LoanOrder.Status.COMPLETED])
        return queryset.filter(status=val)


class GuestPurchasedBookItemInline(admin.TabularInline):
    model = PurchasedBookItem
    extra = 0
    verbose_name = 'Ordered book'
    verbose_name_plural = 'Ordered new books'
    readonly_fields = ('title_bn_snapshot', 'author_bn_snapshot', 'unit_sale_price_bdt', 'quantity', 'subtotal_bdt')
    fields = ('book', 'title_bn_snapshot', 'author_bn_snapshot', 'unit_sale_price_bdt', 'quantity', 'subtotal_bdt')


@admin.register(GuestBookOrder)
class GuestBookOrderAdmin(BilingualChoicesAdminMixin, admin.ModelAdmin):
    """Dedicated Admin view for Non-Member & Guest book purchases (no loan/return clutter)."""

    list_display = (
        'order_code',
        'buyer_display',
        'books_summary',
        'guest_stage_badge',
        'payment_display',
        'total_payable_display',
        'ordered_at',
        'quick_guest_action',
    )
    list_filter = (
        GuestOrderStageFilter,
        OrderTimeFilter,
        PaymentMethodFilter,
        CourierZoneFilter,
    )
    date_hierarchy = 'ordered_at'
    search_fields = (
        'order_code',
        'delivery_name_bn',
        'delivery_phone',
        'delivery_whatsapp',
        'delivery_email',
        'user__email',
        'mfs_trx_id',
        'courier_tracking_info',
        'purchased_items__title_bn_snapshot',
    )
    readonly_fields = (
        'order_code',
        'is_member_order',
        'ordered_at',
        'dispatched_at',
        'delivered_at',
        'completed_at',
    )
    fieldsets = (
        ('Order Overview (Non-Member / Guest Purchase)', {
            'fields': ('order_code', 'status', 'user', 'is_member_order', 'ordered_at'),
        }),
        ('Buyer Contact & Delivery Address', {
            'fields': (
                ('delivery_name_bn', 'delivery_phone', 'delivery_whatsapp'),
                'delivery_email',
                ('delivery_division_bn', 'delivery_district_bn', 'delivery_area_bn'),
                'delivery_address_line_bn',
            ),
        }),
        ('Outbound Delivery & Payment', {
            'fields': (
                ('courier_zone', 'courier_tracking_info'),
                ('dispatched_at', 'delivered_at', 'completed_at'),
                ('payment_method', 'mfs_provider', 'mfs_sender_phone', 'mfs_trx_id'),
                ('buy_subtotal_bdt', 'courier_fee_bdt', 'total_payable_bdt'),
            ),
        }),
        ('Admin Notes', {
            'fields': ('admin_note',),
        }),
    )
    inlines = [GuestPurchasedBookItemInline]
    actions = (
        'action_guest_mark_dispatched',
        'action_guest_mark_delivered',
    )

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .filter(is_member_order=False)
            .select_related('user')
            .prefetch_related('purchased_items')
            .annotate(_buy_count=Count('purchased_items', distinct=True))
        )

    def changelist_view(self, request, extra_context=None):
        if request.method == 'POST' and '_advance_guest_order' in request.POST:
            if not self.has_change_permission(request):
                raise PermissionDenied
            raw = (request.POST.get('_advance_guest_order') or '').strip()
            parts = raw.split(':', 1)
            if len(parts) == 2 and parts[0].isdigit():
                order = GuestBookOrder.objects.filter(pk=int(parts[0]), is_member_order=False).first()
                target = parts[1]
                if order:
                    if target == 'dispatched':
                        mark_order_dispatched(order)
                        self.message_user(
                            request,
                            f'{order.order_code}: Marked Dispatched.',
                            level=messages.SUCCESS,
                        )
                    elif target == 'delivered':
                        now = timezone.now()
                        if not order.dispatched_at:
                            order.dispatched_at = now
                        if not order.delivered_at:
                            order.delivered_at = now
                        order.completed_at = now
                        order.status = LoanOrder.Status.COMPLETED
                        order.save(update_fields=['status', 'dispatched_at', 'delivered_at', 'completed_at'])
                        self.message_user(
                            request,
                            f'{order.order_code}: Marked Delivered & Completed.',
                            level=messages.SUCCESS,
                        )
            return HttpResponseRedirect(request.get_full_path())
        return super().changelist_view(request, extra_context=extra_context)

    def save_model(self, request, obj, form, change):
        obj.is_member_order = False
        now = timezone.now()
        if obj.status == LoanOrder.Status.DISPATCHED and not obj.dispatched_at:
            obj.dispatched_at = now
        elif obj.status in (LoanOrder.Status.DELIVERED, LoanOrder.Status.COMPLETED):
            if not obj.dispatched_at:
                obj.dispatched_at = now
            if not obj.delivered_at:
                obj.delivered_at = now
            if not obj.completed_at:
                obj.completed_at = now
            obj.status = LoanOrder.Status.COMPLETED
        super().save_model(request, obj, form, change)

    @admin.display(description='Buyer', ordering='delivery_name_bn')
    def buyer_display(self, obj):
        tag = 'Guest' if not obj.user_id else 'Non-member'
        phone = obj.delivery_phone or '—'
        wa = f' · WA: {obj.delivery_whatsapp}' if obj.delivery_whatsapp and obj.delivery_whatsapp != obj.delivery_phone else ''
        return format_html(
            '<strong>{}</strong> <span style="background:#f1f5f9;color:#475569;padding:1px 6px;border-radius:999px;font-size:10px;font-weight:600;">{}</span>'
            '<br><span style="color:#64748b;font-size:11px;">{}{}</span>',
            obj.delivery_name_bn or '—',
            tag,
            phone,
            wa,
        )

    @admin.display(description='Books')
    def books_summary(self, obj):
        items = list(obj.purchased_items.all())
        if not items:
            return '—'
        total_qty = sum(i.quantity for i in items)
        first_title = items[0].title_bn_snapshot
        extra = f' +{len(items) - 1} more' if len(items) > 1 else ''
        return format_html(
            '<strong>{} pcs</strong><br><span style="color:#64748b;font-size:11px;">{}{}</span>',
            total_qty,
            first_title,
            extra,
        )

    @admin.display(description='Status', ordering='status')
    def guest_stage_badge(self, obj):
        label, fg, bg = PURCHASE_ONLY_STAGE_META.get(obj.status, (obj.get_status_display(), '#334155', '#E2E8F0'))
        return format_html(
            '<span style="display:inline-block;padding:3px 10px;border-radius:999px;'
            'font-size:11px;font-weight:600;color:{};background:{};white-space:nowrap;">{}</span>',
            fg, bg, label,
        )

    @admin.display(description='Payment', ordering='payment_method')
    def payment_display(self, obj):
        if obj.payment_method == LoanOrder.PaymentMethod.MFS:
            return format_html(
                '<span style="color:#0F766E;font-weight:600;">{}</span><br><span style="font-size:11px;color:#64748b;">{}</span>',
                obj.mfs_provider or 'MFS',
                obj.mfs_trx_id or '—',
            )
        return 'COD'

    @admin.display(description='Total', ordering='total_payable_bdt')
    def total_payable_display(self, obj):
        return format_html(
            '<strong>৳{}</strong><br><span style="color:#64748b;font-size:11px;">Books ৳{} + Del ৳{}</span>',
            obj.total_payable_bdt,
            obj.buy_subtotal_bdt,
            obj.courier_fee_bdt,
        )

    @admin.display(description='Next Step')
    def quick_guest_action(self, obj):
        btn_style = (
            'padding:3px 9px;border-radius:5px;border:1px solid #cbd5e1;'
            'background:#ffffff;color:#0f172a;font-size:11px;font-weight:600;'
            'cursor:pointer;white-space:nowrap;'
        )
        if obj.status == LoanOrder.Status.RECEIVED:
            return format_html(
                '<button type="submit" name="_advance_guest_order" value="{}:dispatched" style="{}">Dispatch →</button>',
                obj.pk, btn_style,
            )
        if obj.status == LoanOrder.Status.DISPATCHED:
            return format_html(
                '<button type="submit" name="_advance_guest_order" value="{}:delivered" '
                'style="{}background:#0F766E;color:#fff;border-color:#0F766E;">Mark Delivered ✓</button>',
                obj.pk, btn_style,
            )
        return format_html('<span style="color:#0F766E;font-size:11px;font-weight:600;">{}</span>', '✓ Delivered')

    @admin.action(description='Mark selected orders Dispatched')
    def action_guest_mark_dispatched(self, request, queryset):
        count = 0
        for order in queryset.exclude(status=LoanOrder.Status.COMPLETED):
            mark_order_dispatched(order)
            count += 1
        self.message_user(request, f'Marked {count} non-member order(s) Dispatched.', level=messages.SUCCESS)

    @admin.action(description='Mark selected orders Delivered (Completed)')
    def action_guest_mark_delivered(self, request, queryset):
        now = timezone.now()
        count = 0
        for order in queryset.exclude(status=LoanOrder.Status.COMPLETED):
            if not order.dispatched_at:
                order.dispatched_at = now
            if not order.delivered_at:
                order.delivered_at = now
            order.completed_at = now
            order.status = LoanOrder.Status.COMPLETED
            order.save(update_fields=['status', 'dispatched_at', 'delivered_at', 'completed_at'])
            count += 1
        self.message_user(request, f'Marked {count} non-member order(s) Delivered.', level=messages.SUCCESS)
