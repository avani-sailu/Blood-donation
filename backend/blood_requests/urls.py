from django.urls import path

from . import views

app_name = 'blood_requests'

urlpatterns = [
    path('', views.home, name='home'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('requests/', views.request_list, name='list'),
    path('requests/new/', views.create_request, name='create'),
    path('requests/mine/', views.my_requests, name='my_requests'),
    path('requests/accepted/', views.accepted_requests, name='accepted_requests'),
    path('requests/<int:pk>/', views.request_detail, name='detail'),
    path('requests/<int:pk>/edit/', views.edit_request, name='edit'),
    path('requests/<int:pk>/accept/', views.accept_request, name='accept'),
    path('requests/<int:pk>/select/<int:acceptance_pk>/', views.select_donor, name='select_donor'),
    path('requests/<int:pk>/in-progress/', views.start_progress, name='start_progress'),
    path('requests/<int:pk>/complete/', views.complete_request, name='complete'),
    path('requests/<int:pk>/cancel/', views.cancel_request, name='cancel'),
    path('acceptances/<int:pk>/withdraw/', views.withdraw_acceptance, name='withdraw'),
]
