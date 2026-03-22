from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from chat.models import ChatRoom
from listings.models import Listing
from offers.models import Offer
from offers.services import accept_offer


User = get_user_model()


class DealAccessTests(TestCase):
    def setUp(self):
        self.seller = User.objects.create_user(username='deal_seller', password='pw12345')
        self.buyer = User.objects.create_user(username='deal_buyer', password='pw12345')
        self.other = User.objects.create_user(username='deal_other', password='pw12345')
        self.listing = Listing.objects.create(
            seller=self.seller,
            title='Bike',
            description='Road bike',
            price=Decimal('300.00'),
        )
        self.room = ChatRoom.objects.create(
            listing=self.listing,
            buyer=self.buyer,
            seller=self.seller,
        )
        self.offer = Offer.objects.create(
            room=self.room,
            proposer=self.buyer,
            amount=Decimal('275.00'),
            status=Offer.Status.PENDING,
        )
        _, self.deal = accept_offer(offer_id=self.offer.id, actor=self.seller)

    def test_non_participant_cannot_view_deal_detail(self):
        self.client.login(username='deal_other', password='pw12345')

        response = self.client.get(reverse('deal_detail', args=[self.deal.id]))

        self.assertEqual(response.status_code, 403)
