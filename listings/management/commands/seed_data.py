import random
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.files import File
from django.core.management.base import BaseCommand
from django.utils import timezone

from listings.models import Listing, ListingImage


class Command(BaseCommand):
    help = "Seed DealForge with realistic marketplace listings."

    SEED_USER_PREFIX = "seed_seller_"
    TARGET_COUNT = 72

    CATEGORY_DATA = {
        "electronics": {
            "items": [
                "iPhone 13 Pro Max",
                "Samsung Galaxy S23 Ultra",
                "Gaming Laptop RTX 3060",
                "MacBook Air M2",
                "Sony WH-1000XM5 Headphones",
                "Dell XPS 15",
                "OnePlus 12 5G",
                "iPad Air 5th Gen",
                "Canon Mirrorless Camera EOS R50",
                "JBL Bluetooth Speaker",
                "ASUS TUF Gaming Laptop",
                "Apple Watch Series 9",
                "Samsung 4K Smart TV 55 Inch",
                "Lenovo IdeaPad Slim 5",
                "Bose SoundLink Flex",
            ],
            "descriptions": [
                "Well maintained and lightly used. Perfect for everyday use and still performs smoothly.",
                "Clean condition with reliable battery life and solid performance. Ideal for someone upgrading on a budget.",
                "Genuine product in excellent working condition. Selling because I recently moved to a newer setup.",
            ],
            "price_range": (6500, 98000),
        },
        "food": {
            "items": [
                "Chicken Biryani Homemade",
                "Mutton Biryani Family Pack",
                "Chocolate Truffle Cake",
                "Blueberry Cheesecake Jar",
                "Paneer Wrap Combo",
                "Spicy Mixture Snack Box",
                "Fresh Brownie Pack",
                "Masala Chips Party Pack",
                "Healthy Granola Jar",
                "Dessert Box Assorted",
                "Paneer Tikka Meal Box",
                "Cold Coffee Bottle Pack",
            ],
            "descriptions": [
                "Freshly prepared with quality ingredients and rich flavor. Great for a quick meal or group order.",
                "Made in a hygienic kitchen and packed carefully. Tastes best on the same day.",
                "Popular repeat-order item with balanced seasoning and generous portions.",
            ],
            "price_range": (120, 1800),
        },
        "clothes": {
            "items": [
                "Nike Air Sneakers",
                "Oversized Cotton Hoodie",
                "Slim Fit Formal Shirt",
                "Adidas Running Shoes",
                "Casual Denim Jacket",
                "Puma Streetwear Tee",
                "Winter Fleece Sweatshirt",
                "Leather Chelsea Boots",
                "Minimalist White Sneakers",
                "Printed Summer Shirt",
                "Relaxed Fit Cargo Pants",
                "Classic Black Hoodie",
                "Women's Linen Kurta Set",
                "Sports Training Shorts",
            ],
            "descriptions": [
                "Comfortable fit with very little wear. Easy to style and still looks premium.",
                "Original item in great condition. Fabric and finish are both solid for daily use.",
                "Bought recently and used sparingly. Selling because the size no longer works for me.",
            ],
            "price_range": (450, 8500),
        },
        "courses": {
            "items": [
                "Python for Beginners Course",
                "UI UX Design Bootcamp",
                "Full Stack Web Development Course",
                "Fitness Transformation Program",
                "Digital Marketing Masterclass",
                "Graphic Design Essentials",
                "Data Analytics with Excel",
                "Advanced React Workshop",
                "Interview Prep Coding Course",
                "Personal Branding Course",
                "Photography Editing Masterclass",
                "No Code Startup Builder Course",
            ],
            "descriptions": [
                "Structured course with clear lessons and practical projects. Good for fast learning.",
                "Useful if you want a guided learning path with notes, examples, and implementation support.",
                "Popular training program that covers fundamentals well and gives you enough to build confidence quickly.",
            ],
            "price_range": (999, 18000),
        },
        "random": {
            "items": [
                "Study Table Wooden Finish",
                "Office Chair Ergonomic",
                "Atomic Habits Book",
                "Bookshelf 4 Tier",
                "Bean Bag XL",
                "Coffee Table Minimal",
                "Kindle Paperwhite",
                "Acoustic Guitar Starter Kit",
                "Table Lamp Warm Light",
                "Wireless Keyboard and Mouse",
                "Yoga Mat Premium",
                "Backpack Travel 45L",
                "Wooden Wall Shelf",
                "Chess Set Classic",
                "Water Bottle Stainless Steel",
                "Single Bed Mattress",
                "Cookware Non Stick Set",
                "Bluetooth Study Lamp",
            ],
            "descriptions": [
                "Useful household item in dependable condition. Great value for the current price.",
                "Looks clean, works well, and fits nicely into a home or work setup.",
                "Selling after limited use. A practical pickup for someone who wants quality without paying retail.",
            ],
            "price_range": (250, 22000),
        },
    }

    def add_arguments(self, parser):
        parser.add_argument(
            "--count",
            type=int,
            default=self.TARGET_COUNT,
            help="Number of listings to create. Default: 72",
        )
        parser.add_argument(
            "--keep-existing",
            action="store_true",
            help="Keep previously seeded users and listings instead of clearing them first.",
        )

    def handle(self, *args, **options):
        count = max(50, min(options["count"], 80))
        keep_existing = options["keep_existing"]

        self.stdout.write(self.style.NOTICE("Seeding DealForge marketplace data..."))

        sellers = self._get_or_create_sellers()
        if not keep_existing:
            self._clear_previous_seed_data(sellers)

        image_files = self._get_sample_images()
        created = self._create_listings(count=count, sellers=sellers, image_files=image_files)

        self.stdout.write(self.style.SUCCESS(
            f"Successfully created {created} marketplace listings across multiple categories."
        ))

    def _get_or_create_sellers(self):
        user_model = get_user_model()
        sellers = list(user_model.objects.order_by("id")[:6])

        if len(sellers) >= 5:
            return sellers

        for index in range(1, 9):
            username = f"{self.SEED_USER_PREFIX}{index}"
            user, created = user_model.objects.get_or_create(
                username=username,
                defaults={
                    "email": f"{username}@dealforge.test",
                    "trust_score": random.randint(58, 94),
                },
            )
            if created:
                user.set_password("seedpass123")
                user.save(update_fields=["password"])
            sellers.append(user)

        return sellers[:8]

    def _clear_previous_seed_data(self, sellers):
        seller_ids = [seller.id for seller in sellers if seller.username.startswith(self.SEED_USER_PREFIX)]
        if seller_ids:
            Listing.objects.filter(seller_id__in=seller_ids).delete()

    def _get_sample_images(self):
        image_dir = Path("media/listings")
        if not image_dir.exists():
            return []
        return [path for path in image_dir.iterdir() if path.is_file()]

    def _create_listings(self, count, sellers, image_files):
        created_count = 0
        category_names = list(self.CATEGORY_DATA.keys())

        for index in range(count):
            category_key = category_names[index % len(category_names)]
            category_config = self.CATEGORY_DATA[category_key]
            title = random.choice(category_config["items"])
            description = " ".join(
                random.sample(category_config["descriptions"], k=2)
            )
            min_price, max_price = category_config["price_range"]

            listing = Listing.objects.create(
                seller=random.choice(sellers),
                title=title,
                description=description,
                price=self._random_price(min_price, max_price),
                is_active=True,
                status="active",
                views=random.randint(0, 220),
            )

            random_created_at = timezone.now() - timedelta(
                days=random.randint(0, 21),
                hours=random.randint(0, 23),
                minutes=random.randint(0, 59),
            )
            Listing.objects.filter(id=listing.id).update(created_at=random_created_at)

            if image_files and random.random() < 0.78:
                self._attach_image(listing, random.choice(image_files))

            created_count += 1

        return created_count

    def _random_price(self, min_price, max_price):
        amount = random.randint(min_price, max_price)
        rounded = round(amount / 10) * 10
        return Decimal(str(rounded))

    def _attach_image(self, listing, image_path):
        with image_path.open("rb") as image_handle:
            listing_image = ListingImage(listing=listing)
            listing_image.image.save(image_path.name, File(image_handle), save=True)
