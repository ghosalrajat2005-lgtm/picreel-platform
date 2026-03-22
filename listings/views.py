from decimal import Decimal, InvalidOperation

import stripe
from accounts.models import Notification
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from datetime import timedelta

from .models import Listing, ListingImage, Order, OrderItem, Wishlist
from .forms import ListingForm

stripe.api_key = settings.STRIPE_SECRET_KEY


def _get_cart(request):
    cart = request.session.get('cart', {})
    return cart if isinstance(cart, dict) else {}


def _save_cart(request, cart):
    request.session['cart'] = cart
    request.session.modified = True


def _create_notification(user, message):
    Notification.objects.create(user=user, message=message)


def _mark_order_paid(order):
    if order.is_paid:
        return False

    order.is_paid = True
    order.status = Order.STATUS_PAID
    order.payment_method = 'Stripe Checkout (Test Mode)'
    order.save(update_fields=['is_paid', 'status', 'payment_method'])
    _create_notification(order.user, f'Payment successful for Order #{order.id}.')
    print(f"[Stripe] Order {order.id} marked as paid.")
    return True


def _build_cart_items(cart):
    cart_items = []
    total_price = Decimal('0.00')
    total_items = 0

    for listing_id, item in cart.items():
        quantity = int(item.get('quantity', 0) or 0)
        if quantity <= 0:
            continue

        price = Decimal(str(item.get('price', 0) or 0))
        line_total = price * quantity
        total_items += quantity
        total_price += line_total
        cart_items.append(
            {
                'listing_id': int(listing_id),
                'title': item.get('title', 'Untitled listing'),
                'price': price,
                'image': item.get('image', ''),
                'quantity': quantity,
                'line_total': line_total,
            }
        )

    return cart_items, total_price, total_items


def listing_list(request):
    listings_qs = (
        Listing.objects.filter(is_active=True)
        .select_related('seller')
        .prefetch_related('images')
    )

    query = (request.GET.get('q') or '').strip()
    min_price_raw = (request.GET.get('min_price') or '').strip()
    max_price_raw = (request.GET.get('max_price') or '').strip()
    recent = (request.GET.get('recent') or '').strip()
    sort = (request.GET.get('sort') or '').strip()

    if query:
        listings_qs = listings_qs.filter(title__icontains=query)

    try:
        if min_price_raw:
            min_price = Decimal(min_price_raw)
            listings_qs = listings_qs.filter(price__gte=min_price)
    except InvalidOperation:
        min_price_raw = ''

    try:
        if max_price_raw:
            max_price = Decimal(max_price_raw)
            listings_qs = listings_qs.filter(price__lte=max_price)
    except InvalidOperation:
        max_price_raw = ''

    if recent == '1':
        recent_cutoff = timezone.now() - timedelta(days=7)
        listings_qs = listings_qs.filter(created_at__gte=recent_cutoff)

    if sort == 'price_asc':
        listings_qs = listings_qs.order_by('price', '-created_at')
    elif sort == 'price_desc':
        listings_qs = listings_qs.order_by('-price', '-created_at')
    else:
        sort = ''
        listings_qs = listings_qs.order_by('-created_at')

    listings = list(listings_qs)
    trending_listings = sorted(
        listings,
        key=lambda listing: (listing.views, listing.created_at.timestamp()),
        reverse=True,
    )[:12]
    deal_listings = sorted(
        listings,
        key=lambda listing: (listing.price, -listing.created_at.timestamp()),
    )[:12]
    new_listings = sorted(
        listings,
        key=lambda listing: listing.created_at.timestamp(),
        reverse=True,
    )[:12]
    premium_listings = sorted(
        listings,
        key=lambda listing: (listing.price, listing.views),
        reverse=True,
    )[:12]

    wishlisted_ids = set()
    if request.user.is_authenticated and listings:
        listing_ids = [listing.id for listing in listings]
        wishlisted_ids = set(
            Wishlist.objects.filter(user=request.user, listing_id__in=listing_ids)
            .values_list('listing_id', flat=True)
        )

    return render(
        request,
        'listings/listing_list.html',
        {
            'listings': listings,
            'trending_listings': trending_listings,
            'deal_listings': deal_listings,
            'new_listings': new_listings,
            'premium_listings': premium_listings,
            'total_listings_count': len(listings),
            'wishlisted_ids': wishlisted_ids,
            'filters': {
                'q': query,
                'min_price': min_price_raw,
                'max_price': max_price_raw,
                'recent': recent,
                'sort': sort,
            },
        },
    )

def listing_detail(request, id):
    listing = get_object_or_404(
        Listing.objects.select_related('seller').prefetch_related('images'),
        id=id,
    )

    # Count unique detail views per browser session to avoid simple refresh inflation.
    viewed_listing_ids = request.session.get('viewed_listing_ids', [])
    if id not in viewed_listing_ids:
        Listing.objects.filter(id=listing.id).update(views=F('views') + 1)
        listing.views += 1
        viewed_listing_ids.append(id)
        request.session['viewed_listing_ids'] = viewed_listing_ids

    listing_images = list(listing.all_images)
    is_wishlisted = False
    cart = _get_cart(request)
    if request.user.is_authenticated:
        is_wishlisted = Wishlist.objects.filter(user=request.user, listing=listing).exists()
    return render(
        request,
        'listings/listing_detail.html',
        {
            'listing': listing,
            'listing_images': listing_images,
            'is_wishlisted': is_wishlisted,
            'is_in_cart': str(listing.id) in cart,
        },
    )

@login_required
def listing_create(request):
    if request.method == 'POST':
        form = ListingForm(request.POST, request.FILES)
        if form.is_valid():
            listing = form.save(commit=False)
            listing.seller = request.user
            listing.save()
            for image_file in form.cleaned_data['images']:
                ListingImage.objects.create(
                    listing=listing,
                    image=image_file,
                )
            return redirect('listing_list')
    else:
        form = ListingForm()
    
    return render(request, 'listings/listing_form.html', {'form': form})


@login_required
def toggle_wishlist(request, listing_id):
    if request.method != 'POST':
        return redirect('listing_detail', id=listing_id)

    listing = get_object_or_404(Listing, id=listing_id)
    wishlist_item = Wishlist.objects.filter(user=request.user, listing=listing)
    if wishlist_item.exists():
        wishlist_item.delete()
    else:
        Wishlist.objects.create(user=request.user, listing=listing)

    next_url = request.POST.get('next')
    if next_url:
        return redirect(next_url)
    return redirect('listing_detail', id=listing_id)


def add_to_cart(request, listing_id):
    if request.method != 'POST':
        return redirect('listing_detail', id=listing_id)

    listing = get_object_or_404(
        Listing.objects.select_related('seller').prefetch_related('images'),
        id=listing_id,
        is_active=True,
    )
    cart = _get_cart(request)
    cart_key = str(listing.id)
    image_url = listing.primary_image.image_url if listing.primary_image else ''

    if cart_key in cart:
        cart[cart_key]['quantity'] += 1
    else:
        cart[cart_key] = {
            'title': listing.title,
            'price': float(listing.price),
            'image': image_url,
            'quantity': 1,
        }

    _save_cart(request, cart)
    messages.success(request, f'"{listing.title}" added to your cart.')

    next_url = request.POST.get('next')
    if next_url:
        return redirect(next_url)
    return redirect('listing_detail', id=listing_id)


def remove_from_cart(request, listing_id):
    if request.method != 'POST':
        return redirect('cart_view')

    cart = _get_cart(request)
    removed_item = cart.pop(str(listing_id), None)
    if removed_item is not None:
        _save_cart(request, cart)
        messages.info(request, f'"{removed_item.get("title", "Item")}" removed from your cart.')

    next_url = request.POST.get('next')
    if next_url:
        return redirect(next_url)
    return redirect('cart_view')


def cart_view(request):
    cart = _get_cart(request)
    cart_items, total_price, total_items = _build_cart_items(cart)

    return render(
        request,
        'listings/cart.html',
        {
            'cart_items': cart_items,
            'total_price': total_price,
            'total_items': total_items,
        },
    )


@login_required
def place_order(request):
    if request.method != 'POST':
        return redirect('cart_view')

    cart = _get_cart(request)
    cart_items, total_price, total_items = _build_cart_items(cart)

    if not cart_items or total_items == 0:
        messages.warning(request, 'Your cart is empty. Add something before placing an order.')
        return redirect('cart_view')

    listing_map = {
        listing.id: listing
        for listing in Listing.objects.filter(
            id__in=[item['listing_id'] for item in cart_items],
            is_active=True,
        )
    }

    if len(listing_map) != len(cart_items):
        messages.error(request, 'Some cart items are no longer available. Please review your cart and try again.')
        return redirect('cart_view')

    with transaction.atomic():
        order = Order.objects.create(
            user=request.user,
            total_price=total_price,
            status=Order.STATUS_PENDING,
            payment_method='Fake Payment Gateway',
            is_paid=False,
        )

        OrderItem.objects.bulk_create(
            [
                OrderItem(
                    order=order,
                    listing=listing_map[item['listing_id']],
                    title=item['title'],
                    price=item['price'],
                    quantity=item['quantity'],
                )
                for item in cart_items
            ]
        )

    request.session['cart'] = {}
    request.session['last_order_id'] = order.id
    request.session.modified = True
    _create_notification(request.user, f'Order #{order.id} created successfully.')
    messages.success(request, f'Order #{order.id} created. Continue to Stripe test checkout to pay.')
    return redirect('checkout', order_id=order.id)


@login_required
def create_checkout_session(request, order_id):
    order = get_object_or_404(
        Order.objects.filter(user=request.user).prefetch_related('items'),
        id=order_id,
    )

    if order.is_paid:
        messages.info(request, f'Order #{order.id} has already been paid.')
        return redirect('order_success')

    if not settings.STRIPE_SECRET_KEY:
        print('[Stripe] STRIPE_SECRET_KEY is missing.')
        messages.error(request, 'Stripe is not configured yet. Please contact support.')
        return redirect('order_history')

    try:
        session = stripe.checkout.Session.create(
            mode='payment',
            payment_method_types=['card'],
            line_items=[
                {
                    'price_data': {
                        'currency': 'inr',
                        'unit_amount': int((item.price * 100).quantize(Decimal('1'))),
                        'product_data': {
                            'name': item.title,
                        },
                    },
                    'quantity': item.quantity,
                }
                for item in order.items.all()
            ],
            metadata={
                'order_id': str(order.id),
            },
            success_url=request.build_absolute_uri(reverse('order_success')),
            cancel_url=request.build_absolute_uri(reverse('order_cancel')),
        )
        request.session['last_order_id'] = order.id
        request.session.modified = True
        print(f"[Stripe] Checkout session created for order {order.id}: {session.id}")
        return redirect(session.url, permanent=False)
    except Exception as exc:
        print(f"[Stripe] Checkout session creation failed for order {order.id}: {exc}")
        messages.error(request, 'Unable to start Stripe checkout right now. Please try again.')
        return redirect('order_history')


@login_required
def order_history(request):
    orders = (
        Order.objects.filter(user=request.user)
        .prefetch_related('items', 'items__listing')
        .order_by('-created_at')
    )
    return render(
        request,
        'listings/order_history.html',
        {
            'orders': orders,
            'order_status_choices': Order.STATUS_CHOICES,
            'can_manage_orders': request.user.is_staff,
        },
    )


@login_required
def order_success(request):
    order_id = request.session.get('last_order_id')
    order = None

    if order_id:
        order = (
            Order.objects.filter(user=request.user, id=order_id)
            .prefetch_related('items')
            .first()
        )

    if order is None:
        latest_order = Order.objects.filter(user=request.user).order_by('-created_at').first()
        if latest_order is None:
            messages.info(request, 'Place an order first to see your confirmation page.')
            return redirect('cart_view')
        order = latest_order

    return render(
        request,
        'listings/order_success.html',
        {
            'order': order,
        },
    )


@login_required
def order_cancel(request):
    messages.info(request, 'Stripe checkout was cancelled. Your order is still pending payment.')
    return redirect('order_history')


@login_required
def update_order_status(request, order_id, status=None):
    if not request.user.is_staff:
        return HttpResponseForbidden('Only staff users can update order statuses.')

    order = get_object_or_404(Order, id=order_id)
    next_url = request.POST.get('next') or request.GET.get('next') or reverse('order_history')
    requested_status = request.POST.get('status') or status
    valid_statuses = {choice[0] for choice in Order.STATUS_CHOICES}

    if requested_status not in valid_statuses:
        messages.error(request, 'Please choose a valid order status.')
        return redirect(next_url)

    order.status = requested_status
    if requested_status == Order.STATUS_PAID:
        order.is_paid = True
    order.save(update_fields=['status', 'is_paid'])

    readable_status = order.get_status_display().lower()
    _create_notification(order.user, f'Your order #{order.id} is now {readable_status}.')
    messages.success(request, f'Order #{order.id} updated to {order.get_status_display()}.')
    return redirect(next_url)


@login_required
def notifications(request):
    if request.method == 'POST':
        Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
        messages.success(request, 'All notifications marked as read.')
        return redirect('notifications')

    user_notifications = list(Notification.objects.filter(user=request.user))
    unread_ids = [notification.id for notification in user_notifications if not notification.is_read]
    if unread_ids:
        Notification.objects.filter(id__in=unread_ids).update(is_read=True)
        for notification in user_notifications:
            notification.is_read = True

    return render(
        request,
        'listings/notifications.html',
        {
            'notifications': user_notifications,
            'unread_count': len(unread_ids),
        },
    )


@csrf_exempt
def stripe_webhook(request):
    if request.method != 'POST':
        return HttpResponse(status=405)

    payload = request.body
    sig_header = request.META.get('HTTP_STRIPE_SIGNATURE', '')

    if not settings.STRIPE_ENDPOINT_SECRET:
        print('[Stripe] STRIPE_ENDPOINT_SECRET is missing.')
        return HttpResponse(status=400)

    try:
        event = stripe.Webhook.construct_event(
            payload=payload,
            sig_header=sig_header,
            secret=settings.STRIPE_ENDPOINT_SECRET,
        )
    except ValueError as exc:
        print(f"[Stripe] Invalid webhook payload: {exc}")
        return HttpResponse(status=400)
    except stripe.error.SignatureVerificationError as exc:
        print(f"[Stripe] Invalid webhook signature: {exc}")
        return HttpResponse(status=400)
    except Exception as exc:
        print(f"[Stripe] Webhook processing error: {exc}")
        return HttpResponse(status=400)

    event_type = event['type'] if isinstance(event, dict) else event.type
    print(event_type)

    if event_type == 'checkout.session.completed':
        session = event['data']['object'] if isinstance(event, dict) else event.data.object
        metadata = session.get('metadata', {}) if isinstance(session, dict) else getattr(session, 'metadata', {}) or {}
        order_id = metadata.get('order_id')
        print(order_id)

        if order_id:
            try:
                order = Order.objects.get(id=order_id)
                was_updated = _mark_order_paid(order)
                if was_updated:
                    print('Payment confirmed via webhook')
            except Order.DoesNotExist:
                print(f"[Stripe] Order {order_id} not found for completed checkout session.")
        else:
            print('[Stripe] checkout.session.completed missing order_id metadata.')

    return HttpResponse(status=200)


@login_required
def wishlist_list(request):
    wishlist_items = (
        Wishlist.objects.filter(user=request.user)
        .select_related('listing', 'listing__seller')
        .prefetch_related('listing__images')
        .order_by('-created_at')
    )
    listings = [item.listing for item in wishlist_items]
    wishlisted_ids = {listing.id for listing in listings}

    return render(
        request,
        'listings/wishlist_list.html',
        {
            'listings': listings,
            'wishlisted_ids': wishlisted_ids,
        },
    )
