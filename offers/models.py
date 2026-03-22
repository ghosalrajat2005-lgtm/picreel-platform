from django.db import models
from django.conf import settings
from chat.models import ChatRoom


class Offer(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        ACCEPTED = 'accepted', 'Accepted'
        REJECTED = 'rejected', 'Rejected'
        EXPIRED = 'expired', 'Expired'
        COUNTERED = 'countered', 'Countered'

    room = models.ForeignKey(ChatRoom, on_delete=models.CASCADE, related_name='offers')
    proposer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='offers_made')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    note = models.TextField(blank=True, null=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    parent = models.ForeignKey('self', null=True, blank=True, on_delete=models.CASCADE, related_name='counter_offers')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=0), name='offer_amount_gt_zero'),
        ]

    def __str__(self):
        return f"Offer of {self.amount} by {self.proposer.username} ({self.status})"
