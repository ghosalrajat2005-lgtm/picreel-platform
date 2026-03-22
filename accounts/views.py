from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.http import Http404
from .forms import CustomUserCreationForm
from listings.models import Listing, Wishlist
from deals.models import Deal
from deals.services import list_deals_for_user, get_deal_for_user


def _sample_addresses(user):
    return [
        {
            'id': 1,
            'label': 'Home',
            'name': user.get_full_name() or user.username.title(),
            'line_1': '24 Riverfront Residency',
            'line_2': 'Near City Mall',
            'city': 'Bengaluru',
            'state': 'Karnataka',
            'postal_code': '560034',
            'phone': '+91 98765 43210',
            'is_default': True,
        },
        {
            'id': 2,
            'label': 'Office',
            'name': user.get_full_name() or user.username.title(),
            'line_1': '7th Floor, Nova Tech Park',
            'line_2': 'Outer Ring Road',
            'city': 'Bengaluru',
            'state': 'Karnataka',
            'postal_code': '560103',
            'phone': '+91 99887 66554',
            'is_default': False,
        },
    ]


def _sample_payment_methods():
    return [
        {
            'brand': 'Visa',
            'last4': '4821',
            'holder': 'Rajat Ghosal',
            'expiry': '08/28',
            'is_default': True,
        },
        {
            'brand': 'Mastercard',
            'last4': '1174',
            'holder': 'Rajat Ghosal',
            'expiry': '02/27',
            'is_default': False,
        },
    ]


def _account_summary(user):
    deals = list(list_deals_for_user(user=user))
    active_listings = Listing.objects.filter(seller=user, is_active=True).prefetch_related('images')
    wishlist_items = (
        Wishlist.objects.filter(user=user)
        .select_related('listing', 'listing__seller')
        .prefetch_related('listing__images')
        .order_by('-created_at')
    )
    listings = list(active_listings[:6])
    wishlist_listings = [item.listing for item in wishlist_items[:8]]

    return {
        'orders': deals,
        'orders_count': len(deals),
        'active_listings': listings,
        'active_listings_count': active_listings.count(),
        'wishlist_listings': wishlist_listings,
        'wishlist_count': wishlist_items.count(),
        'saved_addresses': _sample_addresses(user),
        'payment_methods': _sample_payment_methods(),
    }


def _order_status_meta(status):
    mapping = {
        'completed': ('Delivered', 'delivered'),
        'cancelled': ('Cancelled', 'cancelled'),
        'finalized': ('Pending', 'pending'),
    }
    return mapping.get(status, ('Pending', 'pending'))

def register(request):
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('login')
    else:
        form = CustomUserCreationForm()
    return render(request, 'accounts/register.html', {'form': form})


@login_required
def profile_hub(request):
    summary = _account_summary(request.user)
    return render(
        request,
        'accounts/profile_hub.html',
        summary,
    )


@login_required
def orders_page(request):
    deals = list(list_deals_for_user(user=request.user))
    orders = []
    for deal in deals:
        order_status, status_key = _order_status_meta(deal.status)
        listing = deal.offer.room.listing
        orders.append(
            {
                'deal': deal,
                'listing': listing,
                'image': listing.primary_image,
                'status_label': order_status,
                'status_key': status_key,
            }
        )

    return render(
        request,
        'accounts/orders.html',
        {'orders': orders},
    )


@login_required
def order_detail_page(request, deal_id):
    try:
        deal = get_deal_for_user(deal_id=deal_id, user=request.user)
    except PermissionDenied:
        raise
    except Deal.DoesNotExist as exc:
        raise Http404 from exc
    status_label, status_key = _order_status_meta(deal.status)
    return render(
        request,
        'accounts/order_detail.html',
        {
            'deal': deal,
            'status_label': status_label,
            'status_key': status_key,
            'listing': deal.offer.room.listing,
            'listing_image': deal.offer.room.listing.primary_image,
        },
    )


@login_required
def addresses_page(request):
    return render(
        request,
        'accounts/addresses.html',
        {'addresses': _sample_addresses(request.user)},
    )


@login_required
def payments_page(request):
    return render(
        request,
        'accounts/payments.html',
        {'payment_methods': _sample_payment_methods()},
    )


@login_required
def settings_page(request):
    return render(
        request,
        'accounts/settings.html',
        {
            'saved_addresses_count': len(_sample_addresses(request.user)),
            'payment_methods_count': len(_sample_payment_methods()),
        },
    )


def seller_profile(request, username):
    user_model = get_user_model()
    seller = get_object_or_404(user_model, username=username)
    listings = (
        Listing.objects.filter(seller=seller, is_active=True)
        .prefetch_related('images')
        .order_by('-created_at')
    )
    return render(
        request,
        'accounts/seller_profile.html',
        {
            'seller': seller,
            'listings': listings,
        },
    )
