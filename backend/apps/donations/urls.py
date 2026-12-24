from django.urls import path

from apps.donations import views

app_name = 'donations'

urlpatterns = [
    path('donate/', views.leaderboard_view, name='leaderboard'),
    path('api/donors/<int:donor_id>/books/', views.api_donor_books_view, name='api_donor_books'),
]
