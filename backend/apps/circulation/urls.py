from django.urls import path

from apps.circulation import views

app_name = 'circulation'

urlpatterns = [
    path('api/cart/', views.api_cart_get, name='api_cart_get'),
    path('api/cart/borrow/add/', views.api_cart_borrow_add, name='api_cart_borrow_add'),
    path('api/cart/borrow/remove/', views.api_cart_borrow_remove, name='api_cart_borrow_remove'),
    path('api/cart/buy/add/', views.api_cart_buy_add, name='api_cart_buy_add'),
    path('api/cart/buy/update/', views.api_cart_buy_update, name='api_cart_buy_update'),
    path('api/cart/buy/remove/', views.api_cart_buy_remove, name='api_cart_buy_remove'),
]
