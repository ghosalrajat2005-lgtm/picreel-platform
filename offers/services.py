from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from deals.services import create_deal_for_accepted_offer

from .models import Offer


class OfferStateError(ValidationError):
    pass


def _create_notification(*, user, message):
    from accounts.models import Notification

    Notification.objects.create(user=user, message=message)


def ensure_room_participant(user, room):
    if user != room.buyer and user != room.seller:
        raise PermissionDenied("You are not a participant in this chat room.")


def _lock_offer(offer_id):
    return (
        Offer.objects.select_for_update()
        .select_related('proposer', 'room__buyer', 'room__seller', 'room__listing')
        .get(id=offer_id)
    )


def get_offer_for_user(*, offer_id, user):
    offer = (
        Offer.objects.select_related('proposer', 'room__buyer', 'room__seller', 'room__listing')
        .get(id=offer_id)
    )
    ensure_room_participant(user, offer.room)
    return offer


@transaction.atomic
def create_offer(*, room, proposer, amount, note="", parent=None):
    ensure_room_participant(proposer, room)

    if room.listing.status == 'in_deal':
        raise OfferStateError("This listing is already closed.")

    room_offers = room.offers.select_for_update()
    if room_offers.filter(status=Offer.Status.PENDING).exists():
        raise OfferStateError("There is already a pending offer in this room.")

    if room_offers.filter(status=Offer.Status.ACCEPTED).exists():
        raise OfferStateError("This room already has an accepted offer.")

    offer = Offer.objects.create(
        room=room,
        proposer=proposer,
        amount=amount,
        note=note,
        status=Offer.Status.PENDING,
        parent=parent,
    )
    recipient = room.seller if proposer == room.buyer else room.buyer
    _create_notification(
        user=recipient,
        message=f"New offer from {proposer.username} on {room.listing.title}: ${amount}",
    )
    return offer


@transaction.atomic
def accept_offer(*, offer_id, actor):
    offer = _lock_offer(offer_id)
    room = offer.room
    room_offers = room.offers.select_for_update()
    ensure_room_participant(actor, room)

    if room.listing.status == 'in_deal' and offer.status != Offer.Status.ACCEPTED:
        raise OfferStateError("This listing is already closed.")

    # Lock every current offer in the room so two acceptance requests
    # cannot both pass the accepted-offer check concurrently.
    list(room_offers.values_list('id', flat=True))

    if actor == offer.proposer:
        raise PermissionDenied("You cannot accept your own offer.")

    if offer.status == Offer.Status.ACCEPTED:
        deal, _ = create_deal_for_accepted_offer(offer=offer, actor=actor)
        return offer, deal

    if offer.status != Offer.Status.PENDING:
        raise OfferStateError("This offer is no longer pending.")

    other_accepted_exists = room_offers.filter(
        status=Offer.Status.ACCEPTED
    ).exclude(id=offer.id).exists()
    if other_accepted_exists:
        raise OfferStateError("This room already has an accepted offer.")

    offer.status = Offer.Status.ACCEPTED
    offer.save(update_fields=['status'])

    room_offers.filter(status=Offer.Status.PENDING).exclude(id=offer.id).update(
        status=Offer.Status.REJECTED
    )

    try:
        deal, _ = create_deal_for_accepted_offer(offer=offer, actor=actor)
    except ValueError as exc:
        raise OfferStateError(str(exc)) from exc

    _create_notification(
        user=offer.proposer,
        message=f"Your offer on {room.listing.title} was accepted.",
    )

    return offer, deal


@transaction.atomic
def reject_offer(*, offer_id, actor):
    offer = _lock_offer(offer_id)
    ensure_room_participant(actor, offer.room)

    if actor == offer.proposer:
        raise PermissionDenied("You cannot reject your own offer.")

    if offer.status != Offer.Status.PENDING:
        raise OfferStateError("This offer is no longer pending.")

    offer.status = Offer.Status.REJECTED
    offer.save(update_fields=['status'])
    return offer


@transaction.atomic
def counter_offer(*, offer_id, actor, amount, note=""):
    original_offer = _lock_offer(offer_id)
    room = original_offer.room
    ensure_room_participant(actor, room)

    if room.listing.status == 'in_deal':
        raise OfferStateError("This listing is already closed.")

    if actor == original_offer.proposer:
        raise PermissionDenied("You cannot counter your own offer.")

    if original_offer.status != Offer.Status.PENDING:
        raise OfferStateError("You can only counter a pending offer.")

    original_offer.status = Offer.Status.COUNTERED
    original_offer.save(update_fields=['status'])

    new_offer = Offer.objects.create(
        room=room,
        proposer=actor,
        amount=amount,
        note=note,
        status=Offer.Status.PENDING,
        parent=original_offer,
    )
    return original_offer, new_offer
