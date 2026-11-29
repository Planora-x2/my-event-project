from django.db import models
from django.conf import settings
from events.models import Event


class Comment(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='comments')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    text = models.TextField()
    vendor_reply = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Comment by {self.user.username} on {self.event.title}"


class ChatMessage(models.Model):
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='sent_messages')
    receiver = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='received_messages', null=True, blank=True)
    room_group_name = models.CharField(max_length=255, null=True, blank=True)
    message = models.TextField()
    channel = models.CharField(max_length=20, default='In-app')
    delivery_status = models.CharField(max_length=40, default='Sent')
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=['room_group_name', 'timestamp'], name='idx_chat_room_ts'),
            models.Index(fields=['sender', 'timestamp'], name='idx_chat_sender_ts'),
        ]

    def __str__(self):
        return f"{self.sender.username}: {self.message[:20]}"


class Rating(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='ratings')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    stars = models.IntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('event', 'user')

    def __str__(self):
        return f"Rating by {self.user.username} for {self.event.title}: {self.stars} stars"


class Notification(models.Model):
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications')
    message = models.TextField()
    link = models.CharField(max_length=255, blank=True, null=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=['recipient', 'is_read', '-created_at'], name='idx_notif_rec_read'),
        ]

    def __str__(self):
        return f"To {self.recipient.username}: {self.message[:20]}"


class LikedEvent(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='liked_events_set')
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='likes')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'event')

    def __str__(self):
        return f"{self.user.username} likes {self.event.title}"


class SavedEvent(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='saved_events_set')
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='saves')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'event')

    def __str__(self):
        return f"{self.user.username} saved {self.event.title}"


class AISession(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='ai_sessions', null=True, blank=True)
    title = models.CharField(max_length=255, default='Planning Assistant')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']

    def __str__(self):
        return f"{self.user.username if self.user else 'Guest'} - {self.title}"


class AITurn(models.Model):
    session = models.ForeignKey(AISession, on_delete=models.CASCADE, related_name='turns')
    role = models.CharField(max_length=20)  # 'user' or 'assistant'
    message = models.TextField()
    actions_taken = models.JSONField(default=list, blank=True)
    vendors = models.JSONField(default=list, blank=True)
    provider = models.CharField(max_length=40, default='local')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"{self.role}: {self.message[:40]}"


class AIConfig(models.Model):
    class Provider(models.TextChoices):
        AUTO = 'auto', 'Auto (Gemini -> OpenAI -> Local)'
        GEMINI = 'gemini', 'Google Gemini'
        OPENAI = 'openai', 'OpenAI / Compatible'
        LOCAL = 'local', 'Built-in Local Agent'

    provider = models.CharField(max_length=20, choices=Provider.choices, default=Provider.AUTO)
    gemini_model = models.CharField(max_length=80, default='gemini-2.5-flash')
    openai_model = models.CharField(max_length=80, default='gpt-4o-mini')
    openai_base_url = models.CharField(max_length=255, default='https://api.openai.com/v1')
    system_prompt = models.TextField(
        blank=True,
        default='You are the Eternally Yours autonomous product AI. Use tools proactively to plan weddings, manage enquiries, bookings, budgets, seating, wedding cards, vendor operations, and admin tasks end-to-end.'
    )
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"AI Config ({self.provider})"
