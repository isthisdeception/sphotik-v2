from django.urls import path

from apps.library import views

app_name = 'library'

urlpatterns = [
    path('', views.home_view, name='home'),
    path('catalog/', views.catalog_view, name='catalog'),
    path('authors/<slug:slug>/', views.author_detail_view, name='author_detail'),
    path('publishers/<slug:slug>/', views.publisher_detail_view, name='publisher_detail'),
    path('books/<slug:slug>/', views.book_detail_view, name='book_detail'),
    path('request/', views.book_request_view, name='request_book'),
    path('api/search/', views.api_search_view, name='api_search'),
    path('api/saved/toggle/<int:book_id>/', views.api_toggle_saved_view, name='api_toggle_saved'),
]
