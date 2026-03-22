from django.db import models
from offers.models import Offer

class Deal(models.Model):
    STATUS_CHOICES = [
        ('finalized', 'Finalized'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled')
    ]

    offer = models.OneToOneField(Offer, on_delete=models.CASCADE, related_name='deal')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='finalized')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Deal for {self.offer.amount} (Offer {self.offer.id})"
