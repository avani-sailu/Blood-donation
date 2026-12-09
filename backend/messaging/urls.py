from django.urls import path

from . import views

app_name = 'messaging'

urlpatterns = [
    path('', views.inbox, name='inbox'),
    path('start/', views.start, name='start'),
    path('<int:pk>/send/', views.send, name='send'),
    path('<int:pk>/poll/', views.poll, name='poll'),
]
