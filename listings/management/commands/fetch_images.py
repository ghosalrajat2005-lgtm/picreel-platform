import os
import re
import time
from io import BytesIO
from pathlib import Path
from urllib.parse import urlencode

import requests
from PIL import Image, UnidentifiedImageError
from django.core.files.base import ContentFile
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db.models import Prefetch

from listings.models import Listing, ListingImage


class Command(BaseCommand):
    help = "Fetch relevant product images from Pexels and attach them to listings."

    API_URL = "https://api.pexels.com/v1/search"
    REQUEST_TIMEOUT = 20
    MAX_RETRIES = 3
    RETRY_DELAY_SECONDS = 1
    STOP_WORDS = {
        "the",
        "and",
        "for",
        "with",
        "from",
        "dealforge",
        "seller",
        "listing",
        "used",
        "new",
        "best",
        "offer",
        "sale",
        "pack",
        "combo",
    }
    CATEGORY_HINTS = {
        "smartphone": {
            "iphone", "phone", "smartphone", "samsung", "oneplus", "pixel", "mobile", "android"
        },
        "laptop": {
            "laptop", "macbook", "notebook", "thinkpad", "vivobook", "gaming"
        },
        "headphones": {
            "headphones", "earbuds", "airpods", "speaker", "audio", "soundbar"
        },
        "food": {
            "biryani", "cake", "dessert", "snack", "pizza", "meal", "food", "brownie", "coffee"
        },
        "fashion": {
            "shirt", "hoodie", "sneakers", "shoes", "jacket", "kurta", "dress", "pants", "tee"
        },
        "furniture": {
            "table", "chair", "desk", "bookshelf", "shelf", "lamp", "mattress", "sofa"
        },
        "book": {
            "book", "books", "kindle", "novel", "reading"
        },
        "course": {
            "course", "bootcamp", "workshop", "training", "python", "react", "design", "fitness"
        },
    }

    def add_arguments(self, parser):
        parser.add_argument(
            "--limit",
            type=int,
            default=0,
            help="Limit the number of listings processed.",
        )
        parser.add_argument(
            "--replace",
            action="store_true",
            help="Replace existing listing images instead of skipping them.",
        )

    def handle(self, *args, **options):
        api_key = "TclJ9u2YKKUkgvOX2aCQiNrYcI9nKe4rjyzylpedKsj7xFafD6BVD849"
        if not api_key:
            raise CommandError("PEXELS_API_KEY not found in environment variables")

        self.stdout.write(self.style.SUCCESS("PEXELS_API_KEY loaded from environment variables."))

        session = requests.Session()
        session.headers.update({
    "Authorization": api_key
    })

        listings = self._get_target_listings(
            replace_existing=options["replace"],
            limit=options["limit"],
        )
        if not listings:
            self.stdout.write(self.style.SUCCESS("No listings need image updates."))
            return

        self.stdout.write(self.style.NOTICE(f"Processing {len(listings)} listings..."))

        updated = 0
        skipped = 0
        failed = 0

        for listing in listings:
            try:
                self._delete_broken_images(listing)
                query = self._build_search_query(listing)
                self.stdout.write(f"[QUERY] {listing.id} - {listing.title}: {query}")

                image_url = self._fetch_image_url(session=session, query=query, listing=listing)
                if not image_url:
                    skipped += 1
                    continue

                image_content = self._download_image(session=session, image_url=image_url, listing=listing)
                if not image_content:
                    skipped += 1
                    continue

                file_name = self._build_filename(listing=listing, image_url=image_url)

                if listing.primary_image and options["replace"]:
                    listing.images.all().delete()

                listing_image = ListingImage(listing=listing)
                content_file = ContentFile(image_content)
                try:
                    listing_image.image.save(file_name, content_file, save=True)
                except ValidationError as exc:
                    failed += 1
                    self.stdout.write(self.style.WARNING(f"[FAILED] {listing.title}: {exc}"))
                    continue

                updated += 1
                self.stdout.write(self.style.SUCCESS(f"[SAVED] Attached image to '{listing.title}'"))
            except Exception as exc:
                failed += 1
                self.stdout.write(self.style.WARNING(f"[FAILED] {listing.title}: {exc}"))
                continue

        self.stdout.write(
            self.style.SUCCESS(
                f"Done. Updated={updated}, Skipped={skipped}, Failed={failed}"
            )
        )

    def _get_target_listings(self, replace_existing, limit):
        listings_qs = (
            Listing.objects.select_related("seller")
            .prefetch_related(Prefetch("images", queryset=ListingImage.objects.order_by("created_at", "id")))
            .order_by("id")
        )
        listings = list(listings_qs)

        if not replace_existing:
            listings = [listing for listing in listings if listing.primary_image is None]

        if limit and limit > 0:
            listings = listings[:limit]

        return listings

    def _delete_broken_images(self, listing):
        broken_images = [image for image in listing.images.all() if not image.has_file]
        for broken_image in broken_images:
            self.stdout.write(
                self.style.WARNING(
                    f"[CLEANUP] Removing broken image {broken_image.id} from '{listing.title}'"
                )
            )
            broken_image.delete()

    def _build_search_query(self, listing):
        title = self._clean_text(listing.title)
        category = self._detect_category(listing=listing, cleaned_title=title)
        parts = [title]
        if category:
            parts.append(category)
        parts.append("product")
        return " ".join(part for part in parts if part).strip()

    def _clean_text(self, value):
        normalized = re.sub(r"[^a-zA-Z0-9\s]", " ", value.lower())
        tokens = [
            token for token in normalized.split()
            if token not in self.STOP_WORDS and not token.startswith("seed_seller")
        ]
        return " ".join(tokens[:5]).strip()

    def _detect_category(self, listing, cleaned_title):
        tokens = set(cleaned_title.split())
        for category_label, keywords in self.CATEGORY_HINTS.items():
            if tokens.intersection(keywords):
                return category_label
        category_attr = getattr(listing, "category", None)
        if category_attr:
            return str(category_attr).strip().lower()
        return ""

    def _fetch_image_url(self, session, query, listing):
        params = urlencode(
            {
                "query": query,
                "per_page": 1,
                "orientation": "square",
            }
        )
        url = f"{self.API_URL}?{params}"
        response = self._request_with_retries(session=session, url=url, listing=listing, stage="search")

        if response is None:
            return None

        if response.status_code == 401:
            raise CommandError(
                "Pexels returned 401 Unauthorized. Check the exported PEXELS_API_KEY value."
            )

        if response.status_code != 200:
            self.stdout.write(self.style.WARNING(f"[SKIP] {listing.title}: search returned {response.status_code}"))
            return None

        data = response.json()
        photos = data.get("photos") or []
        if not photos:
            self.stdout.write(self.style.WARNING(f"[SKIP] {listing.title}: no Pexels results"))
            return None

        src = photos[0].get("src") or {}
        image_url = src.get("large") or src.get("medium")
        if not image_url:
            self.stdout.write(self.style.WARNING(f"[SKIP] {listing.title}: missing usable image URL"))
            return None

        return image_url

    def _download_image(self, session, image_url, listing):
        response = self._request_with_retries(session=session, url=image_url, listing=listing, stage="download")
        if response is None:
            return None

        if response.status_code != 200:
            self.stdout.write(self.style.WARNING(f"[SKIP] {listing.title}: image download returned {response.status_code}"))
            return None

        content_type = (response.headers.get("Content-Type") or "").lower()
        if not content_type.startswith("image/"):
            self.stdout.write(self.style.WARNING(f"[SKIP] {listing.title}: invalid content type '{content_type}'"))
            return None

        image_bytes = response.content
        if not image_bytes:
            self.stdout.write(self.style.WARNING(f"[SKIP] {listing.title}: empty image content"))
            return None

        if not self._is_valid_image(image_bytes):
            self.stdout.write(self.style.WARNING(f"[SKIP] {listing.title}: invalid image payload"))
            return None

        return image_bytes

    def _request_with_retries(self, session, url, listing, stage):
        last_error = None
        for attempt in range(1, self.MAX_RETRIES + 1):
            try:
                response = session.get(url, timeout=self.REQUEST_TIMEOUT)
                return response
            except requests.RequestException as exc:
                last_error = exc
                self.stdout.write(
                    self.style.WARNING(
                        f"[RETRY] {listing.title}: {stage} attempt {attempt}/{self.MAX_RETRIES} failed ({exc})"
                    )
                )
                if attempt < self.MAX_RETRIES:
                    time.sleep(self.RETRY_DELAY_SECONDS)
        if last_error:
            self.stdout.write(self.style.WARNING(f"[SKIP] {listing.title}: {stage} failed after retries"))
        return None

    def _is_valid_image(self, image_bytes):
        try:
            with Image.open(BytesIO(image_bytes)) as image:
                image.verify()
            return True
        except (UnidentifiedImageError, OSError, ValueError):
            return False

    def _build_filename(self, listing, image_url):
        extension = Path(image_url.split("?")[0]).suffix.lower()
        if extension not in {".jpg", ".jpeg", ".png", ".webp"}:
            extension = ".jpg"
        safe_title = re.sub(r"[^a-zA-Z0-9]+", "-", listing.title.lower()).strip("-")[:60]
        return f"{safe_title or 'listing'}-{listing.id}{extension}"
