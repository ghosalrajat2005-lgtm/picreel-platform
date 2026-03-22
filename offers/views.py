from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import redirect

from chat.models import ChatRoom
from chat.services import get_room_for_user

from .forms import OfferForm
from .models import Offer
from .services import (
    OfferStateError,
    accept_offer as accept_offer_action,
    counter_offer as counter_offer_action,
    create_offer as create_offer_action,
    get_offer_for_user,
    reject_offer as reject_offer_action,
)

@login_required
def create_offer(request, room_id):
    try:
        room = get_room_for_user(room_id=room_id, user=request.user)
    except ChatRoom.DoesNotExist as exc:
        raise Http404 from exc

    if request.method == 'POST':
        form = OfferForm(request.POST)
        if form.is_valid():
            try:
                create_offer_action(
                    room=room,
                    proposer=request.user,
                    amount=form.cleaned_data['amount'],
                    note=form.cleaned_data.get('note', ''),
                )
            except OfferStateError as exc:
                messages.error(request, exc.messages[0])
            else:
                messages.success(request, "Offer created successfully!")
            return redirect('chat_room', id=room.id)

    return redirect('chat_room', id=room.id)

@login_required
def accept_offer(request, offer_id):
    try:
        offer = get_offer_for_user(offer_id=offer_id, user=request.user)
    except Offer.DoesNotExist as exc:
        raise Http404 from exc

    if request.method == 'POST':
        try:
            accept_offer_action(offer_id=offer.id, actor=request.user)
        except PermissionDenied as exc:
            messages.error(request, exc.args[0])
        except OfferStateError as exc:
            messages.error(request, exc.messages[0])
        else:
            messages.success(request, "Offer accepted! A deal has been created.")
        
    return redirect('chat_room', id=offer.room.id)

@login_required
def reject_offer(request, offer_id):
    try:
        offer = get_offer_for_user(offer_id=offer_id, user=request.user)
    except Offer.DoesNotExist as exc:
        raise Http404 from exc

    if request.method == 'POST':
        try:
            reject_offer_action(offer_id=offer.id, actor=request.user)
        except PermissionDenied as exc:
            messages.error(request, exc.args[0])
        except OfferStateError as exc:
            messages.error(request, exc.messages[0])
        else:
            messages.success(request, "Offer rejected.")
        
    return redirect('chat_room', id=offer.room.id)

@login_required
def counter_offer(request, offer_id):
    try:
        original_offer = get_offer_for_user(offer_id=offer_id, user=request.user)
    except Offer.DoesNotExist as exc:
        raise Http404 from exc
    room = original_offer.room
    
    if request.method == 'POST':
        form = OfferForm(request.POST)
        if form.is_valid():
            try:
                counter_offer_action(
                    offer_id=original_offer.id,
                    actor=request.user,
                    amount=form.cleaned_data['amount'],
                    note=form.cleaned_data.get('note', ''),
                )
            except PermissionDenied as exc:
                messages.error(request, exc.args[0])
            except OfferStateError as exc:
                messages.error(request, exc.messages[0])
            else:
                messages.success(request, "Counter offer submitted successfully!")
        else:
            messages.error(request, "Invalid counter offer submitted.")
            
    return redirect('chat_room', id=room.id)
