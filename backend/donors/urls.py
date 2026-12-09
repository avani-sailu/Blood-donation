from django.urls import path

from . import views

app_name = 'donors'

urlpatterns = [
    path('', views.find_donors, name='find'),
    path('<int:pk>/', views.donor_profile, name='profile'),
    path('availability/', views.donation_interest, name='interest'),
    path('availability/<int:pk>/delete/', views.delete_interest, name='delete_interest'),
    path('availability/remove-expired/', views.remove_expired_interests, name='remove_expired'),
]
