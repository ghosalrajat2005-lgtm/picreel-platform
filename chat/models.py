from django.db import models
from django.conf import settings
from listings.models import Listing


class ChatRoom(models.Model):
    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name='chats')
    buyer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='chats_as_buyer')
    seller = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='chats_as_seller')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['buyer', 'seller', 'listing'],
                name='unique_chat_room_per_buyer_seller_listing',
            ),
            models.CheckConstraint(
                condition=~models.Q(buyer=models.F('seller')),
                name='chat_room_buyer_not_seller',
            ),
        ]

    def __str__(self):
        return f"Chat for {self.listing.title} ({self.buyer.username} & {self.seller.username})"

class Message(models.Model):
    room = models.ForeignKey(ChatRoom, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Message by {self.sender.username} at {self.created_at}"
