"""SPHOTIK (স্ফটিক) — Root URL Configuration."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from apps.core import views as core_views

admin.site.site_header = 'SPHOTIK Admin'
admin.site.site_title = 'SPHOTIK Administration'
admin.site.index_title = 'Library Management'

urlpatterns = [
    path('admin/', admin.site.urls),
    path('rules/', core_views.rules_view, name='rules'),
    path('api/payment-methods/', core_views.api_payment_methods, name='api_payment_methods'),
    path('api/courier-fees/', core_views.api_courier_fees, name='api_courier_fees'),
    path('', include('apps.accounts.urls')),
    path('', include('apps.donations.urls')),
    path('', include('apps.memberships.urls')),
    path('', include('apps.circulation.urls')),
    path('', include('apps.library.urls')),
]

# Serve uploaded user/donor avatars and book photos locally in DEBUG mode
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
