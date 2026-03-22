from django.core.management.base import BaseCommand

from listings.models import ListingImage


class Command(BaseCommand):
    help = "Delete ListingImage rows that do not have an associated stored image file."

    def handle(self, *args, **options):
        broken_images = []
        for listing_image in ListingImage.objects.select_related("listing").order_by("id"):
            if not listing_image.has_file:
                broken_images.append(listing_image)

        if not broken_images:
            self.stdout.write(self.style.SUCCESS("No broken listing images found."))
            return

        deleted_count = 0
        for listing_image in broken_images:
            self.stdout.write(
                self.style.WARNING(
                    f"Deleting broken image {listing_image.id} for listing '{listing_image.listing.title}'"
                )
            )
            listing_image.delete()
            deleted_count += 1

        self.stdout.write(
            self.style.SUCCESS(f"Deleted {deleted_count} broken ListingImage objects.")
        )
