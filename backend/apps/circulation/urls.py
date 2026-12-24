from django.urls import path

from apps.circulation import views

app_name = 'circulation'

urlpatterns = [
    path('checkout/', views.checkout_view, name='checkout'),
    path('checkout/success/<str:order_code>/', views.checkout_success_view, name='checkout_success'),
    path('profile/loans/<str:order_code>/return-request/', views.request_return_pickup_view, name='request_return_pickup'),
    path('profile/loans/<str:order_code>/renew-request/', views.request_loan_renewal_view, name='request_loan_renewal'),
    path('api/cart/', views.api_cart_get, name='api_cart_get'),
    path('api/cart/borrow/add/', views.api_cart_borrow_add, name='api_cart_borrow_add'),
    path('api/cart/borrow/remove/', views.api_cart_borrow_remove, name='api_cart_borrow_remove'),
    path('api/cart/buy/add/', views.api_cart_buy_add, name='api_cart_buy_add'),
    path('api/cart/buy/update/', views.api_cart_buy_update, name='api_cart_buy_update'),
    path('api/cart/buy/remove/', views.api_cart_buy_remove, name='api_cart_buy_remove'),
]
