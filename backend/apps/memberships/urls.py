from django.urls import path

from apps.memberships import views

app_name = 'memberships'

urlpatterns = [
    path('membership/', views.membership_view, name='membership'),
]
