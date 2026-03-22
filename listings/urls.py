from django.urls import path
from . import views

urlpatterns = [
    path('', views.listing_list, name='listing_list'),
    path('cart/', views.cart_view, name='cart_view'),
    path('cart/add/<int:listing_id>/', views.add_to_cart, name='add_to_cart'),
    path('cart/remove/<int:listing_id>/', views.remove_from_cart, name='remove_from_cart'),
    path('orders/', views.order_history, name='order_history'),
    path('orders/place/', views.place_order, name='place_order'),
    path('orders/success/', views.order_success, name='order_success'),
    path('orders/cancel/', views.order_cancel, name='order_cancel'),
    path('checkout/<int:order_id>/', views.create_checkout_session, name='checkout'),
    path('stripe/webhook/', views.stripe_webhook, name='stripe_webhook'),
    path('notifications/', views.notifications, name='notifications'),
    path('order/update/<int:order_id>/', views.update_order_status, name='update_order_status'),
    path('listing/new/', views.listing_create, name='listing_create'),
    path('listing/<int:id>/', views.listing_detail, name='listing_detail'),
    path('listing/<int:listing_id>/wishlist/toggle/', views.toggle_wishlist, name='toggle_wishlist'),
    path('wishlist/', views.wishlist_list, name='wishlist_list'),
]
