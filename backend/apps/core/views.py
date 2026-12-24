"""Core views for SPHOTIK (Unified Rulebook /rules/)."""

from django.shortcuts import render


def rules_view(request):
    """Single all-in-one library rulebook page (/rules/)."""
    return render(request, 'core/rules.html')
