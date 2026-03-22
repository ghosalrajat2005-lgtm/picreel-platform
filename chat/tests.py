from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from accounts.models import Notification
from .models import ChatRoom, Message
from listings.models import Listing


User = get_user_model()


class ChatAccessTests(TestCase):
    def setUp(self):
        self.seller = User.objects.create_user(username='chat_seller', password='pw12345')
        self.buyer = User.objects.create_user(username='chat_buyer', password='pw12345')
        self.other = User.objects.create_user(username='chat_other', password='pw12345')
        self.listing = Listing.objects.create(
            seller=self.seller,
            title='Camera',
            description='Mirrorless',
            price=Decimal('500.00'),
        )
        self.room = ChatRoom.objects.create(
            listing=self.listing,
            buyer=self.buyer,
            seller=self.seller,
        )

    def test_non_participant_cannot_open_chat_room(self):
        self.client.login(username='chat_other', password='pw12345')

        response = self.client.get(reverse('chat_room', args=[self.room.id]))

        self.assertEqual(response.status_code, 403)

    def test_non_participant_cannot_send_message(self):
        self.client.login(username='chat_other', password='pw12345')

        response = self.client.post(reverse('chat_room', args=[self.room.id]), {'body': 'hello'})

        self.assertEqual(response.status_code, 403)
        self.assertFalse(Message.objects.exists())

    def test_sending_message_creates_notification_for_other_participant(self):
        self.client.login(username='chat_buyer', password='pw12345')

        response = self.client.post(reverse('chat_room', args=[self.room.id]), {'body': 'Hello seller'})

        self.assertEqual(response.status_code, 302)
        notification = Notification.objects.get(user=self.seller)
        self.assertIn('New message from chat_buyer', notification.message)


class StartDealFlowTests(TestCase):
    def setUp(self):
        self.seller = User.objects.create_user(username='deal_seller', password='pw12345')
        self.buyer = User.objects.create_user(username='deal_buyer', password='pw12345')
        self.listing = Listing.objects.create(
            seller=self.seller,
            title='Laptop',
            description='Gaming laptop',
            price=Decimal('1200.00'),
        )

    def test_start_chat_requires_authentication(self):
        response = self.client.get(reverse('start_chat', args=[self.listing.id]))

        self.assertEqual(response.status_code, 302)
        self.assertIn('/accounts/login/', response.url)

    def test_seller_cannot_start_chat_with_own_listing(self):
        self.client.login(username='deal_seller', password='pw12345')

        response = self.client.get(reverse('start_chat', args=[self.listing.id]))

        self.assertRedirects(response, reverse('listing_detail', args=[self.listing.id]))
        self.assertEqual(ChatRoom.objects.count(), 0)

    def test_start_chat_creates_room_and_redirects(self):
        self.client.login(username='deal_buyer', password='pw12345')

        response = self.client.get(reverse('start_chat', args=[self.listing.id]))

        room = ChatRoom.objects.get(listing=self.listing, buyer=self.buyer)
        self.assertRedirects(response, reverse('chat_room', args=[room.id]))
        self.assertEqual(room.seller, self.seller)

    def test_start_chat_reuses_existing_room_for_same_listing(self):
        existing_room = ChatRoom.objects.create(
            listing=self.listing,
            buyer=self.buyer,
            seller=self.seller,
        )
        self.client.login(username='deal_buyer', password='pw12345')

        response = self.client.get(reverse('start_chat', args=[self.listing.id]))

        self.assertRedirects(response, reverse('chat_room', args=[existing_room.id]))
        self.assertEqual(ChatRoom.objects.filter(listing=self.listing, buyer=self.buyer).count(), 1)

    def test_buyer_clicks_start_deal_twice_opens_same_chat(self):
        # User A creates listing.
        seller_created_listing = Listing.objects.create(
            seller=self.seller,
            title='Phone',
            description='Excellent condition',
            price=Decimal('300.00'),
        )

        self.client.logout()
        self.client.login(username='deal_buyer', password='pw12345')

        # User B opens listing detail page.
        listing_response = self.client.get(reverse('listing_detail', args=[seller_created_listing.id]))
        self.assertEqual(listing_response.status_code, 200)

        # First Start Deal click: should create and open chat.
        first_response = self.client.get(reverse('start_chat', args=[seller_created_listing.id]))
        first_room = ChatRoom.objects.get(
            listing=seller_created_listing,
            buyer=self.buyer,
            seller=self.seller,
        )
        self.assertRedirects(first_response, reverse('chat_room', args=[first_room.id]))

        # Second Start Deal click: should open same chat room, not create a new one.
        second_response = self.client.get(reverse('start_chat', args=[seller_created_listing.id]))
        self.assertRedirects(second_response, reverse('chat_room', args=[first_room.id]))
        self.assertEqual(
            ChatRoom.objects.filter(
                listing=seller_created_listing,
                buyer=self.buyer,
                seller=self.seller,
            ).count(),
            1,
        )

    def test_start_chat_blocked_when_listing_closed(self):
        self.listing.status = 'in_deal'
        self.listing.save(update_fields=['status'])
        self.client.login(username='deal_buyer', password='pw12345')

        response = self.client.get(reverse('start_chat', args=[self.listing.id]))

        self.assertRedirects(response, reverse('listing_detail', args=[self.listing.id]))
        self.assertEqual(ChatRoom.objects.count(), 0)
