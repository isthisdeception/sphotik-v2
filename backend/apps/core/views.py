"""Core views for SPHOTIK (Unified Rulebook /rules/ & Payment Methods JSON API)."""

from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET

from apps.core.models import get_active_payment_methods, get_delivery_fee_config


def rules_view(request):
    """Single all-in-one library rulebook page (/rules/)."""
    return render(request, 'core/rules.html')


@require_GET
def api_payment_methods(request):
    """Public JSON endpoint serving active backend-managed payment methods."""
    methods = get_active_payment_methods()
    response = JsonResponse({'ok': True, 'payment_methods': methods})
    response['Access-Control-Allow-Origin'] = '*'
    return response


@require_GET
def api_courier_fees(request):
    """Public JSON endpoint serving live backend-managed courier & service fees."""
    cfg = get_delivery_fee_config()
    response = JsonResponse({'ok': True, 'courier_fees': cfg.to_dict()})
    response['Access-Control-Allow-Origin'] = '*'
    return response
