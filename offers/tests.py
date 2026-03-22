from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.test import TestCase
from django.urls import reverse

from accounts.models import Notification
from chat.models import ChatRoom
from deals.models import Deal
from listings.models import Listing

from .models import Offer
from .services import OfferStateError, accept_offer, create_offer, counter_offer


User = get_user_model()


class OfferServiceTests(TestCase):
    def setUp(self):
        self.seller = User.objects.create_user(username='seller', password='pw12345')
        self.buyer = User.objects.create_user(username='buyer', password='pw12345')
        self.other = User.objects.create_user(username='other', password='pw12345')
        self.listing = Listing.objects.create(
            seller=self.seller,
            title='MacBook',
            description='Good condition',
            price=Decimal('1000.00'),
        )
        self.room = ChatRoom.objects.create(
            listing=self.listing,
            buyer=self.buyer,
            seller=self.seller,
        )

    def test_accept_offer_creates_single_deal_and_rejects_other_pending_offers(self):
        accepted_offer = Offer.objects.create(
            room=self.room,
            proposer=self.buyer,
            amount=Decimal('900.00'),
            status=Offer.Status.PENDING,
        )
        competing_offer = Offer.objects.create(
            room=self.room,
            proposer=self.seller,
            amount=Decimal('950.00'),
            status=Offer.Status.PENDING,
        )

        offer, deal = accept_offer(offer_id=accepted_offer.id, actor=self.seller)

        accepted_offer.refresh_from_db()
        competing_offer.refresh_from_db()
        self.listing.refresh_from_db()

        self.assertEqual(offer.id, accepted_offer.id)
        self.assertEqual(accepted_offer.status, Offer.Status.ACCEPTED)
        self.assertEqual(competing_offer.status, Offer.Status.REJECTED)
        self.assertEqual(Deal.objects.count(), 1)
        self.assertEqual(deal.offer_id, accepted_offer.id)
        self.assertEqual(self.listing.status, 'in_deal')

    def test_accept_offer_cannot_transition_same_offer_twice(self):
        offer = Offer.objects.create(
            room=self.room,
            proposer=self.buyer,
            amount=Decimal('900.00'),
            status=Offer.Status.PENDING,
        )

        accept_offer(offer_id=offer.id, actor=self.seller)

        accepted_offer, deal = accept_offer(offer_id=offer.id, actor=self.seller)

        self.assertEqual(accepted_offer.id, offer.id)
        self.assertEqual(deal.offer_id, offer.id)
        self.assertEqual(Deal.objects.count(), 1)

    def test_accept_offer_blocks_accepting_your_own_offer(self):
        offer = Offer.objects.create(
            room=self.room,
            proposer=self.buyer,
            amount=Decimal('900.00'),
            status=Offer.Status.PENDING,
        )

        with self.assertRaises(PermissionDenied):
            accept_offer(offer_id=offer.id, actor=self.buyer)

    def test_accept_offer_blocks_second_accepted_offer_in_room(self):
        first_offer = Offer.objects.create(
            room=self.room,
            proposer=self.buyer,
            amount=Decimal('900.00'),
            status=Offer.Status.PENDING,
        )
        accept_offer(offer_id=first_offer.id, actor=self.seller)

        second_room = ChatRoom.objects.get(id=self.room.id)
        second_offer = Offer.objects.create(
            room=second_room,
            proposer=self.seller,
            amount=Decimal('925.00'),
            status=Offer.Status.PENDING,
        )

        with self.assertRaises(OfferStateError):
            accept_offer(offer_id=second_offer.id, actor=self.buyer)

    def test_create_offer_rejects_non_participant(self):
        with self.assertRaises(PermissionDenied):
            create_offer(
                room=self.room,
                proposer=self.other,
                amount=Decimal('800.00'),
                note='Sneaky',
            )

    def test_create_offer_blocked_when_listing_closed(self):
        self.listing.status = 'in_deal'
        self.listing.save(update_fields=['status'])

        with self.assertRaises(OfferStateError):
            create_offer(
                room=self.room,
                proposer=self.buyer,
                amount=Decimal('800.00'),
                note='Still interested',
            )

    def test_accept_offer_blocked_when_listing_closed(self):
        pending_offer = Offer.objects.create(
            room=self.room,
            proposer=self.buyer,
            amount=Decimal('880.00'),
            status=Offer.Status.PENDING,
        )
        self.listing.status = 'in_deal'
        self.listing.save(update_fields=['status'])

        with self.assertRaises(OfferStateError):
            accept_offer(offer_id=pending_offer.id, actor=self.seller)

    def test_counter_offer_blocked_when_listing_closed(self):
        pending_offer = Offer.objects.create(
            room=self.room,
            proposer=self.buyer,
            amount=Decimal('875.00'),
            status=Offer.Status.PENDING,
        )
        self.listing.status = 'in_deal'
        self.listing.save(update_fields=['status'])

        with self.assertRaises(OfferStateError):
            counter_offer(
                offer_id=pending_offer.id,
                actor=self.seller,
                amount=Decimal('890.00'),
                note='Counter blocked',
            )

    def test_create_offer_creates_notification_for_other_party(self):
        create_offer(
            room=self.room,
            proposer=self.buyer,
            amount=Decimal('845.00'),
            note='Quick offer',
        )

        notification = Notification.objects.get(user=self.seller)
        self.assertIn('New offer from buyer on MacBook', notification.message)

    def test_accept_offer_creates_notification_for_proposer(self):
        pending_offer = Offer.objects.create(
            room=self.room,
            proposer=self.buyer,
            amount=Decimal('900.00'),
            status=Offer.Status.PENDING,
        )

        accept_offer(offer_id=pending_offer.id, actor=self.seller)

        notification = Notification.objects.filter(user=self.buyer).latest('created_at')
        self.assertIn('was accepted', notification.message)


class OfferViewSecurityTests(TestCase):
    def setUp(self):
        self.seller = User.objects.create_user(username='seller2', password='pw12345')
        self.buyer = User.objects.create_user(username='buyer2', password='pw12345')
        self.other = User.objects.create_user(username='other2', password='pw12345')
        self.listing = Listing.objects.create(
            seller=self.seller,
            title='iPhone',
            description='Unlocked',
            price=Decimal('700.00'),
        )
        self.room = ChatRoom.objects.create(
            listing=self.listing,
            buyer=self.buyer,
            seller=self.seller,
        )
        self.offer = Offer.objects.create(
            room=self.room,
            proposer=self.buyer,
            amount=Decimal('650.00'),
            status=Offer.Status.PENDING,
        )

    def test_non_participant_cannot_accept_offer(self):
        self.client.login(username='other2', password='pw12345')

        response = self.client.post(reverse('offers:accept_offer', args=[self.offer.id]))

        self.assertEqual(response.status_code, 403)
        self.offer.refresh_from_db()
        self.assertEqual(self.offer.status, Offer.Status.PENDING)
        self.assertFalse(Deal.objects.exists())

    def test_non_participant_cannot_create_offer(self):
        self.client.login(username='other2', password='pw12345')

        response = self.client.post(
            reverse('offers:create_offer', args=[self.room.id]),
            {'amount': '640.00', 'note': 'intruder'},
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(Offer.objects.count(), 1)

    def test_non_participant_cannot_reject_offer(self):
        self.client.login(username='other2', password='pw12345')

        response = self.client.post(reverse('offers:reject_offer', args=[self.offer.id]))

        self.assertEqual(response.status_code, 403)
        self.offer.refresh_from_db()
        self.assertEqual(self.offer.status, Offer.Status.PENDING)

    def test_non_participant_cannot_counter_offer(self):
        self.client.login(username='other2', password='pw12345')

        response = self.client.post(
            reverse('offers:counter_offer', args=[self.offer.id]),
            {'amount': '660.00', 'note': 'nope'},
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(Offer.objects.count(), 1)
