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
    path('', include('apps.accounts.urls')),
    # Step 1 verification health-check route (Step 4 replaces '/' with library homepage)
    path('', core_views.step1_health_view, name='home'),
]

# Serve uploaded user/donor avatars and book photos locally in DEBUG mode
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
