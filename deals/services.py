from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q

from offers.models import Offer

from .models import Deal


def ensure_deal_participant(user, room):
    if user != room.buyer and user != room.seller:
        raise PermissionDenied("You are not a participant in this chat room.")


def _deal_queryset():
    return Deal.objects.select_related(
        'offer__proposer',
        'offer__room__buyer',
        'offer__room__seller',
        'offer__room__listing',
    )


@transaction.atomic
def create_deal_for_accepted_offer(*, offer, actor):
    room = offer.room
    ensure_deal_participant(actor, room)

    if offer.status != Offer.Status.ACCEPTED:
        raise ValueError("Deals can only be created for accepted offers.")

    existing_deal = (
        Deal.objects.select_for_update()
        .select_related('offer__room__listing')
        .filter(offer__room=room)
        .first()
    )
    if existing_deal:
        if existing_deal.offer_id == offer.id:
            return existing_deal, False
        raise ValueError("A deal has already been created for this room.")

    deal = Deal.objects.create(offer=offer)

    listing = room.listing
    if listing.status != 'in_deal':
        listing.status = 'in_deal'
        listing.save(update_fields=['status'])

    return deal, True


def list_deals_for_user(*, user):
    return _deal_queryset().filter(
        Q(offer__room__buyer=user) | Q(offer__room__seller=user)
    ).order_by('-created_at')


def get_deal_for_user(*, deal_id, user):
    deal = _deal_queryset().get(id=deal_id)
    ensure_deal_participant(user, deal.offer.room)
    return deal
