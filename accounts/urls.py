from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    path('login/', auth_views.LoginView.as_view(template_name='accounts/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('register/', views.register, name='register'),
    path('me/', views.profile_hub, name='profile_hub'),
    path('orders/', views.orders_page, name='orders_page'),
    path('orders/<int:deal_id>/', views.order_detail_page, name='order_detail_page'),
    path('addresses/', views.addresses_page, name='addresses_page'),
    path('payments/', views.payments_page, name='payments_page'),
    path('settings/', views.settings_page, name='settings_page'),
    path('seller/<str:username>/', views.seller_profile, name='seller_profile'),
]
