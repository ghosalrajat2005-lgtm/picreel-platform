from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from listings.models import Listing


User = get_user_model()


class SellerProfileTests(TestCase):
    def test_seller_profile_shows_user_and_active_listings(self):
        seller = User.objects.create_user(username='profile_seller', password='pw12345', trust_score=78)
        Listing.objects.create(
            seller=seller,
            title='Tripod',
            description='Lightweight tripod',
            price=Decimal('24.99'),
            is_active=True,
        )
        Listing.objects.create(
            seller=seller,
            title='Old Listing',
            description='Inactive item',
            price=Decimal('10.00'),
            is_active=False,
        )

        response = self.client.get(reverse('seller_profile', args=[seller.username]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, seller.username)
        self.assertContains(response, 'Trust Score: 78')
        self.assertContains(response, 'Tripod')
        self.assertNotContains(response, 'Old Listing')
