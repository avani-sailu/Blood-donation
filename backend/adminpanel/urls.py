from django.urls import path

from . import views

app_name = 'adminpanel'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('requests/<int:pk>/status/', views.set_request_status, name='set_status'),
    path('users/<int:pk>/remove/', views.remove_user, name='remove_user'),
    path('donors/<int:pk>/availability/', views.set_donor_availability, name='donor_availability'),
    path('reports/<int:pk>/resolve/', views.resolve_report, name='resolve_report'),
    path('requests/<int:pk>/report/', views.report_request, name='report_request'),
    path('reset-demo/', views.reset_demo, name='reset_demo'),
]
