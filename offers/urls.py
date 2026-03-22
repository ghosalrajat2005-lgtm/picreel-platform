from django.urls import path
from . import views

app_name = 'offers'

urlpatterns = [
    path('room/<int:room_id>/create/', views.create_offer, name='create_offer'),
    path('<int:offer_id>/accept/', views.accept_offer, name='accept_offer'),
    path('<int:offer_id>/reject/', views.reject_offer, name='reject_offer'),
    path('<int:offer_id>/counter/', views.counter_offer, name='counter_offer'),
]
