import shutil
import tempfile
from decimal import Decimal
from unittest.mock import patch

from accounts.models import Notification
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Listing, ListingImage, Order, OrderItem, Wishlist


User = get_user_model()
TEST_MEDIA_ROOT = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT)
class ListingImageTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEST_MEDIA_ROOT, ignore_errors=True)

    def setUp(self):
        self.user = User.objects.create_user(username='listing_seller', password='pw12345')

    def test_listing_create_saves_multiple_images(self):
        self.client.login(username='listing_seller', password='pw12345')
        image_one = SimpleUploadedFile('one.jpg', b'filecontent1', content_type='image/jpeg')
        image_two = SimpleUploadedFile('two.jpg', b'filecontent2', content_type='image/jpeg')

        response = self.client.post(
            reverse('listing_create'),
            {
                'title': 'Vintage Camera',
                'description': 'Fully working film camera',
                'price': '199.99',
                'images': [image_one, image_two],
            },
        )

        self.assertEqual(response.status_code, 302)
        listing = Listing.objects.get(title='Vintage Camera')
        self.assertEqual(listing.seller, self.user)
        self.assertEqual(ListingImage.objects.filter(listing=listing).count(), 2)
        self.assertEqual(listing.price, Decimal('199.99'))


class ListingViewCountTests(TestCase):
    def setUp(self):
        self.seller = User.objects.create_user(username='view_seller', password='pw12345')
        self.listing = Listing.objects.create(
            seller=self.seller,
            title='Desk Lamp',
            description='Warm white lamp',
            price=Decimal('49.99'),
        )

    def test_listing_detail_increments_view_count_once_per_session(self):
        url = reverse('listing_detail', args=[self.listing.id])

        first_response = self.client.get(url)
        self.assertEqual(first_response.status_code, 200)
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.views, 1)

        second_response = self.client.get(url)
        self.assertEqual(second_response.status_code, 200)
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.views, 1)

    def test_listing_detail_increments_again_for_new_session(self):
        url = reverse('listing_detail', args=[self.listing.id])

        self.client.get(url)
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.views, 1)

        new_client = self.client_class()
        new_client.get(url)
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.views, 2)


class WishlistTests(TestCase):
    def setUp(self):
        self.seller = User.objects.create_user(username='wish_seller', password='pw12345')
        self.buyer = User.objects.create_user(username='wish_buyer', password='pw12345')
        self.listing = Listing.objects.create(
            seller=self.seller,
            title='Mechanical Keyboard',
            description='Hot-swappable keyboard',
            price=Decimal('89.99'),
        )

    def test_toggle_wishlist_adds_and_removes_item(self):
        self.client.login(username='wish_buyer', password='pw12345')
        url = reverse('toggle_wishlist', args=[self.listing.id])

        add_response = self.client.post(url, {'next': reverse('listing_list')})
        self.assertEqual(add_response.status_code, 302)
        self.assertTrue(Wishlist.objects.filter(user=self.buyer, listing=self.listing).exists())

        remove_response = self.client.post(url, {'next': reverse('listing_list')})
        self.assertEqual(remove_response.status_code, 302)
        self.assertFalse(Wishlist.objects.filter(user=self.buyer, listing=self.listing).exists())

    def test_wishlist_page_requires_login(self):
        response = self.client.get(reverse('wishlist_list'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/accounts/login/', response.url)

    def test_wishlist_page_lists_saved_items(self):
        Wishlist.objects.create(user=self.buyer, listing=self.listing)
        self.client.login(username='wish_buyer', password='pw12345')

        response = self.client.get(reverse('wishlist_list'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.listing.title)


class ListingListFilterTests(TestCase):
    def setUp(self):
        self.seller = User.objects.create_user(username='filter_seller', password='pw12345')
        self.camera = Listing.objects.create(
            seller=self.seller,
            title='Camera Pro',
            description='DSLR',
            price=Decimal('500.00'),
        )
        self.bike = Listing.objects.create(
            seller=self.seller,
            title='City Bike',
            description='Commuter bike',
            price=Decimal('200.00'),
        )

    def test_search_by_title(self):
        response = self.client.get(reverse('listing_list'), {'q': 'camera'})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Camera Pro')
        self.assertNotContains(response, 'City Bike')

    def test_price_filter(self):
        response = self.client.get(reverse('listing_list'), {'min_price': '300', 'max_price': '600'})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Camera Pro')
        self.assertNotContains(response, 'City Bike')

    def test_sort_low_to_high(self):
        response = self.client.get(reverse('listing_list'), {'sort': 'price_asc'})

        self.assertEqual(response.status_code, 200)
        listings = list(response.context['listings'])
        self.assertEqual(listings[0].id, self.bike.id)
        self.assertEqual(listings[1].id, self.camera.id)


class CartTests(TestCase):
    def setUp(self):
        self.seller = User.objects.create_user(username='cart_seller', password='pw12345')
        self.listing = Listing.objects.create(
            seller=self.seller,
            title='Noise Cancelling Headphones',
            description='Over-ear wireless headphones',
            price=Decimal('149.99'),
        )

    def test_add_to_cart_creates_and_increments_session_item(self):
        add_url = reverse('add_to_cart', args=[self.listing.id])

        first_response = self.client.post(add_url, {'next': reverse('listing_detail', args=[self.listing.id])})
        self.assertEqual(first_response.status_code, 302)
        self.assertEqual(self.client.session['cart'][str(self.listing.id)]['quantity'], 1)

        second_response = self.client.post(add_url, {'next': reverse('listing_detail', args=[self.listing.id])})
        self.assertEqual(second_response.status_code, 302)
        self.assertEqual(self.client.session['cart'][str(self.listing.id)]['quantity'], 2)

    def test_cart_context_processor_exposes_total_item_quantity(self):
        session = self.client.session
        session['cart'] = {
            str(self.listing.id): {
                'title': self.listing.title,
                'price': float(self.listing.price),
                'image': '',
                'quantity': 3,
            }
        }
        session.save()

        response = self.client.get(reverse('listing_list'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['total_cart_items'], 3)
        self.assertContains(response, 'Cart (3)')

    def test_remove_from_cart_deletes_session_item(self):
        session = self.client.session
        session['cart'] = {
            str(self.listing.id): {
                'title': self.listing.title,
                'price': float(self.listing.price),
                'image': '',
                'quantity': 1,
            }
        }
        session.save()

        response = self.client.post(reverse('remove_from_cart', args=[self.listing.id]))

        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.session['cart'], {})

    def test_cart_page_shows_line_total_and_total_price(self):
        session = self.client.session
        session['cart'] = {
            str(self.listing.id): {
                'title': self.listing.title,
                'price': float(self.listing.price),
                'image': '',
                'quantity': 2,
            }
        }
        session.save()

        response = self.client.get(reverse('cart_view'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Noise Cancelling Headphones')
        self.assertContains(response, '₹149.99 x 2', html=False)
        self.assertContains(response, '₹299.98', html=False)


class OrderTests(TestCase):
    def setUp(self):
        self.seller = User.objects.create_user(username='order_seller', password='pw12345')
        self.buyer = User.objects.create_user(username='order_buyer', password='pw12345')
        self.listing = Listing.objects.create(
            seller=self.seller,
            title='Smart Speaker',
            description='Voice-enabled speaker',
            price=Decimal('79.99'),
        )

    def test_place_order_requires_login(self):
        response = self.client.post(reverse('place_order'))

        self.assertEqual(response.status_code, 302)
        self.assertIn('/accounts/login/', response.url)

    def test_place_order_redirects_when_cart_empty(self):
        self.client.login(username='order_buyer', password='pw12345')

        response = self.client.post(reverse('place_order'))

        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse('cart_view'))
        self.assertEqual(Order.objects.count(), 0)

    def test_place_order_creates_order_items_and_clears_cart(self):
        self.client.login(username='order_buyer', password='pw12345')
        session = self.client.session
        session['cart'] = {
            str(self.listing.id): {
                'title': self.listing.title,
                'price': float(self.listing.price),
                'image': '',
                'quantity': 2,
            }
        }
        session.save()

        response = self.client.post(reverse('place_order'))

        self.assertEqual(response.status_code, 302)
        order = Order.objects.get()
        self.assertRedirects(response, reverse('checkout', args=[order.id]), fetch_redirect_response=False)
        self.assertEqual(Order.objects.count(), 1)

        self.assertEqual(order.user, self.buyer)
        self.assertEqual(order.total_price, Decimal('159.98'))
        self.assertEqual(order.status, Order.STATUS_PENDING)
        self.assertFalse(order.is_paid)
        self.assertEqual(OrderItem.objects.filter(order=order).count(), 1)

        item = OrderItem.objects.get(order=order)
        self.assertEqual(item.listing, self.listing)
        self.assertEqual(item.title, 'Smart Speaker')
        self.assertEqual(item.price, Decimal('79.99'))
        self.assertEqual(item.quantity, 2)
        self.assertEqual(self.client.session['cart'], {})
        self.assertTrue(Notification.objects.filter(user=self.buyer, message__contains='created').exists())

    @override_settings(STRIPE_SECRET_KEY='sk_test_local')
    @patch('listings.views.stripe.checkout.Session.create')
    def test_stripe_checkout_redirects_for_pending_order(self, mock_create):
        order = Order.objects.create(
            user=self.buyer,
            total_price=Decimal('79.99'),
            status=Order.STATUS_PENDING,
            payment_method='Stripe Checkout (Test Mode)',
            is_paid=False,
        )
        OrderItem.objects.create(
            order=order,
            listing=self.listing,
            title=self.listing.title,
            price=self.listing.price,
            quantity=1,
        )
        self.client.login(username='order_buyer', password='pw12345')
        mock_create.return_value = type(
            'StripeSession',
            (),
            {
                'id': 'cs_test_123',
                'url': 'https://checkout.stripe.com/c/pay/cs_test_123',
            },
        )()

        response = self.client.get(reverse('checkout', args=[order.id]))

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith('https://checkout.stripe.com/') or response.url.startswith('http://checkout.stripe.com/'))

    @override_settings(STRIPE_ENDPOINT_SECRET='whsec_test_local')
    @patch('listings.views.stripe.Webhook.construct_event')
    def test_webhook_marks_order_paid(self, mock_construct_event):
        order = Order.objects.create(
            user=self.buyer,
            total_price=Decimal('79.99'),
            status=Order.STATUS_PENDING,
            payment_method='Stripe Checkout (Test Mode)',
            is_paid=False,
        )

        mock_construct_event.return_value = {
            'type': 'checkout.session.completed',
            'data': {
                'object': {
                    'metadata': {
                        'order_id': str(order.id),
                    }
                }
            },
        }

        response = self.client.post(
            reverse('stripe_webhook'),
            data='{"id":"evt_test"}',
            content_type='application/json',
            HTTP_STRIPE_SIGNATURE='test_signature',
        )

        self.assertEqual(response.status_code, 200)
        order.refresh_from_db()
        self.assertTrue(order.is_paid)
        self.assertEqual(order.status, Order.STATUS_PAID)
        self.assertTrue(Notification.objects.filter(user=self.buyer, message__contains='Payment successful').exists())

    def test_webhook_requires_endpoint_secret(self):
        response = self.client.post(
            reverse('stripe_webhook'),
            data='{}',
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 400)

    def test_order_history_lists_user_orders(self):
        order = Order.objects.create(
            user=self.buyer,
            total_price=Decimal('79.99'),
            status=Order.STATUS_PENDING,
        )
        OrderItem.objects.create(
            order=order,
            listing=self.listing,
            title=self.listing.title,
            price=self.listing.price,
            quantity=1,
        )
        self.client.login(username='order_buyer', password='pw12345')

        response = self.client.get(reverse('order_history'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Order #{}'.format(order.id))
        self.assertContains(response, 'Smart Speaker')

    def test_notifications_page_marks_items_read(self):
        Notification.objects.create(user=self.buyer, message='Order created', is_read=False)
        self.client.login(username='order_buyer', password='pw12345')

        response = self.client.get(reverse('notifications'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Order created')
        self.assertEqual(Notification.objects.filter(user=self.buyer, is_read=False).count(), 0)
