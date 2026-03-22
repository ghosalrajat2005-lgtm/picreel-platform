from django.urls import path
from . import views

urlpatterns = [
    path('', views.chat_list, name='chat_list'),
    path('start-chat/<int:listing_id>/', views.start_chat, name='start_chat'),
    path('start/<int:listing_id>/', views.start_chat, name='start_chat_legacy'),
    path('room/<int:id>/', views.chat_room, name='chat_room'),
]
