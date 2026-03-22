def cart_count(request):
    cart = request.session.get("cart", {})
    total_items = 0

    for item in cart.values():
        try:
            total_items += int(item.get("quantity", 0))
        except (TypeError, ValueError, AttributeError):
            continue

    return {
        "total_cart_items": total_items,
    }
