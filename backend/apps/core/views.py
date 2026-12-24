"""Core views for SPHOTIK (Step 1 health/layout verification)."""

from django.contrib import messages
from django.shortcuts import render


def step1_health_view(request):
    """Temporary Step 1 verification view confirming base.html, Bangla filters, assets, and avatars."""
    if request.GET.get('toast') == '1':
        messages.success(request, 'Django বার্তা ও টোস্ট সিস্টেম সঠিকভাবে কাজ করছে।')

    sample_avatars = [
        {'name': 'রাফিউল ইসলাম', 'role': 'সক্রিয় সদস্য', 'avatar_url': ''},
        {'name': 'তানভীর আহমেদ চৌধুরী', 'role': 'শীর্ষ বই দাতা · ঢাকা', 'avatar_url': ''},
        {'name': 'নুসরাত জাহান মিম', 'role': 'বই দাতা · চট্টগ্রাম', 'avatar_url': ''},
    ]
    return render(request, 'core/step1_verify.html', {
        'sample_avatars': sample_avatars,
        'sample_amount': 1500,
        'sample_large_amount': 125000,
        'sample_books_count': 20,
    })
