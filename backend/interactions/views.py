from django.db import models
from django.utils import timezone
from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.views import APIView
from rest_framework.response import Response
from .models import Comment, ChatMessage, Notification, LikedEvent, SavedEvent, AISession, AITurn, AIConfig
from events.models import Event, Enquiry
from .serializers import CommentSerializer, ChatMessageSerializer, NotificationSerializer
from .ai_agent import run_ai_agent, get_ai_runtime_config, get_tools_for_role
from .delivery import dispatch_channel_message
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync


class CommentViewSet(viewsets.ModelViewSet):
    serializer_class = CommentSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]

    def get_queryset(self):
        queryset = Comment.objects.all().order_by('-created_at')
        event_id = self.request.query_params.get('event')
        if event_id:
            queryset = queryset.filter(event_id=event_id)
        return queryset

    def perform_create(self, serializer):
        comment = serializer.save(user=self.request.user)
        if comment.event.client != self.request.user:
            Notification.objects.create(
                recipient=comment.event.client,
                message=f"{self.request.user.username} reviewed your service: {comment.event.title}",
                link=f"/event/{comment.event.id}"
            )

    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def reply(self, request, pk=None):
        comment = self.get_object()
        if comment.event.client != request.user and request.user.role != 'ADMIN':
            return Response({'error': 'Only the service vendor or admin can reply.'}, status=status.HTTP_403_FORBIDDEN)
        reply_text = (request.data.get('vendor_reply') or '').strip()
        if not reply_text:
            return Response({'error': 'Reply text is required.'}, status=status.HTTP_400_BAD_REQUEST)
        comment.vendor_reply = reply_text
        comment.save(update_fields=['vendor_reply'])
        Notification.objects.create(
            recipient=comment.user,
            message=f"{comment.event.client.username} replied to your review on {comment.event.title}.",
            link=f"/event/{comment.event.id}"
        )
        return Response(CommentSerializer(comment).data)


class ChatMessageViewSet(viewsets.ModelViewSet):
    serializer_class = ChatMessageSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        queryset = ChatMessage.objects.all().order_by('timestamp')
        room = self.request.query_params.get('room')

        if user.role == 'ADMIN' and room and room.startswith('support_'):
            return queryset.filter(room_group_name=room)

        if room and room.startswith('enq_'):
            try:
                enq_id = int(room.split('_')[1])
                enq = Enquiry.objects.select_related('event').filter(id=enq_id).first()
                if enq and (user == enq.user or user == enq.event.client or user.role == 'ADMIN'):
                    return queryset.filter(room_group_name=room)
            except Exception:
                pass

        queryset = queryset.filter(
            models.Q(sender=user) | models.Q(receiver=user) | models.Q(room_group_name=f"support_{user.id}")
        )
        if room:
            queryset = queryset.filter(room_group_name=room)

        return queryset

    def perform_create(self, serializer):
        channel = self.request.data.get('channel') or 'In-app'
        message = serializer.save(sender=self.request.user, channel=channel, delivery_status='Sent')
        recipient_user = message.receiver

        if message.room_group_name and message.room_group_name.startswith('support_'):
            if self.request.user.role == 'CLIENT':
                from django.contrib.auth import get_user_model
                User = get_user_model()
                admins = User.objects.filter(role='ADMIN')
                for admin in admins:
                    Notification.objects.create(recipient=admin, message=f"New support message from {self.request.user.username}.", link="/messages")
                recipient_user = admins.first()
            elif self.request.user.role == 'ADMIN':
                try:
                    client_id = int(message.room_group_name.split('_')[1])
                    from django.contrib.auth import get_user_model
                    recipient_user = get_user_model().objects.get(id=client_id)
                    Notification.objects.create(recipient=recipient_user, message="Admin replied to your support request.", link="/messages")
                except Exception:
                    pass
        elif message.room_group_name and message.room_group_name.startswith('enq_'):
            try:
                enq_id = int(message.room_group_name.split('_')[1])
                enq = Enquiry.objects.select_related('event', 'user').filter(id=enq_id).first()
                if enq:
                    recipient_user = enq.event.client if self.request.user == enq.user else enq.user
                    if recipient_user and recipient_user != self.request.user:
                        Notification.objects.create(recipient=recipient_user, message=f"New message from {self.request.user.username} on {enq.event.title}.", link="/messages")
            except Exception:
                pass
        elif message.receiver and message.receiver != self.request.user:
            Notification.objects.create(recipient=message.receiver, message=f"New message from {self.request.user.username}.", link="/messages")

        if channel != 'In-app':
            delivery = dispatch_channel_message(recipient_user, f"Message from {self.request.user.username}", message.message, channel)
            message.delivery_status = delivery
            message.save(update_fields=['delivery_status'])

        if message.room_group_name:
            channel_layer = get_channel_layer()
            async_to_sync(channel_layer.group_send)(
                message.room_group_name,
                {
                    'type': 'chat_message',
                    'message': message.message,
                    'sender_name': message.sender.username,
                    'timestamp': message.timestamp.isoformat()
                }
            )

    @action(detail=False, methods=['post'])
    def mark_read(self, request):
        room = request.data.get('room')
        if not room:
            return Response({'error': 'room is required.'}, status=400)
        updated = ChatMessage.objects.filter(room_group_name=room, is_read=False).exclude(sender=request.user).update(
            is_read=True, read_at=timezone.now()
        )
        return Response({'marked_read': updated})


class AIChatView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        if not request.user.is_authenticated:
            return Response({'session_id': None, 'turns': []})
        session = AISession.objects.filter(user=request.user).first()
        if not session:
            return Response({'session_id': None, 'turns': []})
        turns = [
            {
                'id': t.id,
                'role': t.role,
                'message': t.message,
                'actions_taken': t.actions_taken,
                'vendors': t.vendors,
                'provider': t.provider,
                'created_at': t.created_at,
            }
            for t in session.turns.all()
        ]
        return Response({'session_id': session.id, 'turns': turns})

    def post(self, request):
        message = (request.data.get('message') or '').strip()
        if not message:
            return Response({'error': 'message is required.'}, status=status.HTTP_400_BAD_REQUEST)

        session_id = request.data.get('session_id')
        session = None
        if request.user.is_authenticated:
            if session_id:
                session = AISession.objects.filter(id=session_id, user=request.user).first()
            if not session:
                session = AISession.objects.filter(user=request.user).first() or AISession.objects.create(
                    user=request.user, title=message[:60]
                )
        else:
            session = AISession.objects.create(user=None, title=message[:60])

        result = run_ai_agent(request, message, session)
        return Response(result, status=status.HTTP_200_OK)

    def delete(self, request):
        if request.user.is_authenticated:
            AISession.objects.filter(user=request.user).delete()
        return Response({'message': 'AI session reset.'})


class AIConfigView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        runtime = get_ai_runtime_config()
        role = request.user.role if request.user.is_authenticated else 'GUEST'
        tools = [{'name': t['name'], 'description': t['description']} for t in get_tools_for_role(role)]
        return Response({
            'active_provider': runtime['active_provider'],
            'configured_provider': runtime['configured_provider'],
            'gemini_model': runtime['gemini_model'],
            'openai_model': runtime['openai_model'],
            'openai_base_url': runtime['openai_base_url'],
            'has_gemini_key': runtime['has_gemini_key'],
            'has_openai_key': runtime['has_openai_key'],
            'system_prompt': runtime['config_obj'].system_prompt if (request.user.is_authenticated and request.user.role == 'ADMIN') else '',
            'role': role,
            'available_tools': tools,
        })

    def patch(self, request):
        if not request.user.is_authenticated or request.user.role != 'ADMIN':
            return Response({'error': 'Admin role required.'}, status=status.HTTP_403_FORBIDDEN)
        cfg, _ = AIConfig.objects.get_or_create(id=1)
        for field in ['provider', 'gemini_model', 'openai_model', 'openai_base_url', 'system_prompt']:
            if field in request.data:
                setattr(cfg, field, request.data[field])
        cfg.save()
        return self.get(request)


class NotificationViewSet(viewsets.ModelViewSet):
    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Notification.objects.filter(recipient=self.request.user).order_by('-created_at')

    @action(detail=False, methods=['post'])
    def clear_all(self, request):
        Notification.objects.filter(recipient=request.user).delete()
        return Response({'message': 'Notifications cleared.'})


class LikedEventsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        liked_event_ids = LikedEvent.objects.filter(user=request.user).values_list('event_id', flat=True)
        return Response(list(liked_event_ids))

    def post(self, request):
        event_id = request.data.get('event_id')
        if not event_id:
            return Response({'error': 'event_id is required'}, status=400)
        try:
            event = Event.objects.get(id=event_id)
        except Event.DoesNotExist:
            return Response({'error': 'Event not found'}, status=404)

        liked, created = LikedEvent.objects.get_or_create(user=request.user, event=event)
        if not created:
            liked.delete()
            return Response({'status': 'unliked', 'event_id': event_id})
        return Response({'status': 'liked', 'event_id': event_id})


class SavedEventsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        saved_event_ids = SavedEvent.objects.filter(user=request.user).values_list('event_id', flat=True)
        return Response(list(saved_event_ids))

    def post(self, request):
        event_id = request.data.get('event_id')
        if not event_id:
            return Response({'error': 'event_id is required'}, status=400)
        try:
            event = Event.objects.get(id=event_id)
        except Event.DoesNotExist:
            return Response({'error': 'Event not found'}, status=404)

        saved, created = SavedEvent.objects.get_or_create(user=request.user, event=event)
        if not created:
            saved.delete()
            return Response({'status': 'unsaved', 'event_id': event_id})
        return Response({'status': 'saved', 'event_id': event_id})
