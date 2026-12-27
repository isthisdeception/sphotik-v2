from django.urls import path

from apps.accounts import views

app_name = 'accounts'

urlpatterns = [
    path('login/', views.login_view, name='login'),
    path('signup/', views.signup_view, name='signup'),
    path('logout/', views.logout_view, name='logout'),
    path('auth/google/', views.google_auth_start_view, name='google_auth'),
    path('auth/google/callback/', views.google_auth_callback_view, name='google_callback'),
    path('verify-email/pending/', views.verify_email_sent_view, name='verify_email_sent'),
    path('verify-email/resend/', views.resend_verification_email_view, name='resend_verification'),
    path('verify-email/<str:token>/', views.verify_email_confirm_view, name='verify_email'),
    path('forgot-password/', views.password_reset_request_view, name='password_reset'),
    path('forgot-password/sent/', views.password_reset_done_view, name='password_reset_done'),
    path('reset-password/<str:uidb64>/<str:token>/', views.password_reset_confirm_view, name='password_reset_confirm'),
    path('profile/', views.profile_view, name='profile'),
    path('profile/avatar/', views.profile_avatar_view, name='profile_avatar'),
    path('profile/update/', views.profile_update_info_view, name='profile_update'),
    path('profile/addresses/add/', views.profile_address_add_view, name='address_add'),
    path('profile/addresses/<int:addr_id>/default/', views.profile_address_default_view, name='address_default'),
    path('profile/addresses/<int:addr_id>/delete/', views.profile_address_delete_view, name='address_delete'),
]
