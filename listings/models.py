from django.db import models
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.exceptions import ValidationError
from io import BytesIO
from PIL import Image, UnidentifiedImageError


class Listing(models.Model):
    seller = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='listings')
    title = models.CharField(max_length=200)
    description = models.TextField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    views = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)
    status = models.CharField(max_length=20, default='active')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.title} - {self.seller.username}"

    @property
    def primary_image(self):
        images = self.all_images
        return images[0] if images else None

    @property
    def valid_images(self):
        prefetched_images = getattr(self, '_prefetched_objects_cache', {}).get('images')
        if prefetched_images is not None:
            return [image for image in prefetched_images if image.has_file]
        return [image for image in self.images.all() if image.has_file]

    @property
    def all_images(self):
        return self.valid_images


class ListingImage(models.Model):
    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name='images')
    image = models.ImageField(upload_to='listings/')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'id']

    def __str__(self):
        return f"Image for {self.listing.title} ({self.id})"

    @property
    def has_file(self):
        if not self.image or not getattr(self.image, 'name', ''):
            return False
        try:
            return self.image.storage.exists(self.image.name)
        except (OSError, ValueError):
            return False

    @property
    def image_url(self):
        if not self.has_file:
            return ''
        try:
            return self.image.url
        except (ValueError, OSError):
            return ''

    def clean(self):
        if not self.image or not getattr(self.image, 'name', ''):
            raise ValidationError("ListingImage requires an actual image file.")

    def save(self, *args, **kwargs):
        skip_optimization = kwargs.pop('_skip_optimization', False)
        if not self.image or not getattr(self.image, 'name', ''):
            raise ValidationError("ListingImage requires an actual image file before saving.")
        self.full_clean()
        super().save(*args, **kwargs)

        if skip_optimization or not self.image:
            return

        try:
            self.image.open('rb')
            img = Image.open(self.image)
            img.load()
        except (UnidentifiedImageError, OSError, ValueError):
            # Keep original file when it is not a valid processable image.
            return

        original_format = (img.format or '').upper()
        if original_format in {'JPG', 'JPEG'}:
            output_format = 'JPEG'
            file_ext = 'jpg'
        elif original_format == 'WEBP':
            output_format = 'WEBP'
            file_ext = 'webp'
        else:
            output_format = 'JPEG'
            file_ext = 'jpg'

        # Preserve transparency safely by using WEBP output when alpha exists.
        if img.mode in ('RGBA', 'LA', 'P') and output_format == 'JPEG':
            output_format = 'WEBP'
            file_ext = 'webp'
            if img.mode in ('RGBA', 'LA'):
                img = img.convert('RGBA')
        elif output_format == 'JPEG' and img.mode != 'RGB':
            img = img.convert('RGB')

        # Resize while maintaining aspect ratio; small images stay unchanged.
        img.thumbnail((800, 800), Image.Resampling.LANCZOS)

        output = BytesIO()
        save_kwargs = {'optimize': True}
        if output_format in {'JPEG', 'WEBP'}:
            save_kwargs['quality'] = 70
        img.save(output, format=output_format, **save_kwargs)
        output.seek(0)

        image_name_root = self.image.name.rsplit('.', 1)[0]
        optimized_name = f"{image_name_root}.{file_ext}"
        self.image.save(optimized_name, ContentFile(output.read()), save=False)
        super().save(update_fields=['image'])


class Wishlist(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='wishlist_items')
    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name='wishlisted_by')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'listing'], name='unique_wishlist_item_per_user_listing'),
        ]

    def __str__(self):
        return f"{self.user.username} wishlist: {self.listing.title}"


class Order(models.Model):
    STATUS_PENDING = 'pending'
    STATUS_PAID = 'paid'
    STATUS_SHIPPED = 'shipped'
    STATUS_DELIVERED = 'delivered'
    STATUS_CANCELLED = 'cancelled'
    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending'),
        (STATUS_PAID, 'Paid'),
        (STATUS_SHIPPED, 'Shipped'),
        (STATUS_DELIVERED, 'Delivered'),
        (STATUS_CANCELLED, 'Cancelled'),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='orders')
    created_at = models.DateTimeField(auto_now_add=True)
    total_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
    payment_method = models.CharField(max_length=100, blank=True, default='Fake Payment Gateway')
    is_paid = models.BooleanField(default=False)

    class Meta:
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f"Order #{self.id} for {self.user.username}"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name='order_items')
    title = models.CharField(max_length=200)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField(default=1)

    def __str__(self):
        return f"{self.title} x {self.quantity}"
