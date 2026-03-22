from .models import Notification


def notifications(request):
    if not request.user.is_authenticated:
        return {
            'nav_notifications': [],
            'nav_unread_notifications_count': 0,
        }

    nav_notifications = list(
        Notification.objects.filter(user=request.user)
        .only('id', 'message', 'is_read', 'created_at')[:8]
    )
    nav_unread_notifications_count = Notification.objects.filter(
        user=request.user,
        is_read=False,
    ).count()

    return {
        'nav_notifications': nav_notifications,
        'nav_unread_notifications_count': nav_unread_notifications_count,
    }


def cart(request):
    cart = request.session.get('cart', {})
    total_cart_items = 0
    for item in cart.values():
        try:
            total_cart_items += int(item.get('quantity', 0))
        except (TypeError, ValueError):
            continue

    return {
        'total_cart_items': total_cart_items,
    }
