from django.db.models import Prefetch, Q

from offers.models import Offer
from offers.services import ensure_room_participant

from .models import ChatRoom, Message


def room_offer_queryset():
    return Offer.objects.select_related('proposer').order_by('-created_at')


def list_rooms_for_user(*, user):
    return ChatRoom.objects.select_related('listing', 'buyer', 'seller').filter(
        Q(buyer=user) | Q(seller=user)
    ).distinct().order_by('-created_at')


def get_room_for_user(*, room_id, user):
    room = ChatRoom.objects.select_related('listing', 'buyer', 'seller').prefetch_related(
        Prefetch(
            'messages',
            queryset=Message.objects.select_related('sender').order_by('created_at'),
            to_attr='ordered_messages',
        ),
        Prefetch(
            'offers',
            queryset=room_offer_queryset(),
            to_attr='ordered_offers',
        ),
    ).get(id=room_id)
    ensure_room_participant(user, room)
    return room


def send_message(*, room, sender, body):
    ensure_room_participant(sender, room)
    message = Message.objects.create(
        room=room,
        sender=sender,
        body=body,
    )
    recipient = room.seller if sender == room.buyer else room.buyer

    from accounts.models import Notification

    Notification.objects.create(
        user=recipient,
        message=f"New message from {sender.username} on {room.listing.title}.",
    )
    return message
