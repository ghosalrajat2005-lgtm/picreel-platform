from django.http import Http404
from django.db import IntegrityError, transaction
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from listings.models import Listing
from offers.forms import OfferForm
from .models import ChatRoom
from .services import get_room_for_user, list_rooms_for_user, send_message

@login_required
def chat_list(request):
    chats = list_rooms_for_user(user=request.user)

    return render(request, 'chat/chat_list.html', {'chats': chats})

@login_required
def start_chat(request, listing_id):
    listing = get_object_or_404(Listing.objects.select_related('seller'), id=listing_id)
    seller = listing.seller
    buyer = request.user

    # Listing already closed by an accepted deal.
    if listing.status == 'in_deal':
        return redirect('listing_detail', id=listing_id)

    # Cannot start deal with own listing.
    if buyer == seller:
        return redirect('listing_detail', id=listing_id)

    # Reuse an existing room for this exact listing/buyer/seller trio when present.
    existing_room = ChatRoom.objects.filter(
        listing=listing,
        buyer=buyer,
        seller=seller,
    ).first()
    if existing_room:
        return redirect('chat_room', id=existing_room.id)

    try:
        with transaction.atomic():
            room, _ = ChatRoom.objects.get_or_create(
                listing=listing,
                buyer=buyer,
                seller=seller,
            )
    except IntegrityError:
        # Concurrent requests may race on the unique (buyer, seller, listing) constraint.
        room = ChatRoom.objects.get(listing=listing, buyer=buyer, seller=seller)
    
    return redirect('chat_room', id=room.id)

@login_required
def chat_room(request, id):
    try:
        room = get_room_for_user(room_id=id, user=request.user)
    except ChatRoom.DoesNotExist as exc:
        raise Http404 from exc

    if request.method == 'POST':
        body = (request.POST.get('body') or '').strip()
        if body:
            send_message(
                room=room,
                sender=request.user,
                body=body,
            )
            return redirect('chat_room', id=id)

    messages = room.ordered_messages
    offers = room.ordered_offers
    pending_offer_exists = any(offer.status == 'pending' for offer in offers)
    offer_form = OfferForm()
    chat_partner = room.seller if request.user == room.buyer else room.buyer

    last_seen = chat_partner.last_login
    is_online = False
    if last_seen:
        is_online = (timezone.now() - last_seen).total_seconds() <= 300
    
    return render(request, 'chat/chat_room.html', {
        'room': room,
        'messages': messages,
        'offers': offers,
        'pending_offer_exists': pending_offer_exists,
        'offer_form': offer_form,
        'chat_partner': chat_partner,
        'chat_partner_last_seen': last_seen,
        'chat_partner_is_online': is_online,
    })
